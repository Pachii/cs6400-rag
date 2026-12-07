#!/usr/bin/env python3
"""Generate QASPER or FiQA propositions with many Codex CLI calls in parallel. Resumable."""
from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import platform
import queue
import random
import re
import signal
import statistics
import subprocess
import sys
import threading
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

try:
    import resource  # not available on Windows
except ImportError:
    resource = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ragsys.propositions as P  # noqa: E402
from ragsys.fiqa import load_split as load_fiqa  # noqa: E402

# The generator throws away codex's stderr, but that's where the token count is, so grab it here.
_thread = threading.local()
_real_run = subprocess.run


def _recording_run(*args, **kwargs):
    result = _real_run(*args, **kwargs)
    _thread.stderr = result.stderr
    return result


subprocess.run = _recording_run

TOKENS = re.compile(rb"tokens used\s*([\d,]+)")
WINDOW_S = 45  # seconds per measurement window
MAX_ATTEMPTS = 6


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# What codex prints when the account is out of usage.
USAGE_PHRASES = ("usage limit", "usage_limit", "out of credits", "try again at")
MODEL_LINE = re.compile(rb"^model: (.+)$", re.M)


def classify(exc: Exception, stderr: bytes = b"", passage: str = "") -> str:
    text = str(exc).lower()
    # The error is at the end of stderr. Stderr also echoes the passage, so skip phrases the passage contains.
    tail = text + " " + (stderr or b"")[-800:].decode("utf-8", "replace").lower()
    passage = passage.lower()
    if any(phrase in tail and phrase not in passage for phrase in USAGE_PHRASES):
        return "usage_limit"
    if "429" in text or "rate limit" in text or "too many requests" in text:
        return "rate_limit"
    if "timed out" in text:
        return "timeout"
    if isinstance(exc, ValueError):
        return "bad_output"
    return "other"


@dataclass
class Task:
    """One passage to generate propositions for."""
    paper_id: str
    pid: int
    title: str
    section: str
    text: str

    def key(self, model: str) -> tuple[str, int, str, str, str]:
        return (self.paper_id, self.pid, P._generation_hash(self.title, self.section, self.text), model, P.PROMPT_VERSION)

    @property
    def label(self) -> str:
        return self.paper_id if self.pid == 0 and not self.title else f"{self.paper_id}:{self.pid}"


def load_tasks(args) -> tuple[list[Task], dict]:
    """All non-empty passages of the dataset, plus some info for the log."""
    if args.dataset == "fiqa":
        documents = list(load_fiqa("test").documents.values())
        tasks = [Task(d.document_id, 0, d.title, "", d.text) for d in documents if d.text]
        info = {"corpus": "BEIR FiQA, full corpus", "documents": len(documents),
                "empty_documents_skipped": len(documents) - len(tasks)}
    else:
        from ragsys.qasper import load_split as load_qasper  # needs the datasets package

        sample = json.loads(Path(args.sample).read_text(encoding="utf-8"))
        data = load_qasper(sample["split"])
        by_qid = data.by_qid()
        paper_ids = sorted({by_qid[item["qid"]].paper_id for item in sample["questions"]})
        tasks = [
            Task(paper_id, paragraph.pid, data.papers[paper_id].title, paragraph.section, paragraph.text)
            for paper_id in paper_ids for paragraph in data.papers[paper_id].paragraphs
        ]
        info = {"corpus": f"QASPER {sample['split']}, papers of {Path(args.sample).name}", "documents": len(paper_ids),
                "empty_documents_skipped": 0}
    if args.only_ids_file:
        wanted = {line.strip() for line in Path(args.only_ids_file).read_text(encoding="utf-8").splitlines() if line.strip()}
        tasks = [t for t in tasks if t.paper_id in wanted]
        info["restricted_to_ids_in"] = str(args.only_ids_file)
    info["words_in_corpus"] = sum(len(t.text.split()) for t in tasks)
    return tasks, info


def load_average() -> float:
    try:
        return os.getloadavg()[0]
    except (AttributeError, OSError):  # Windows has no load average
        return 0.0


def identity(record: dict) -> tuple:
    return (record["paper_id"], record["pid"], record.get("prompt_version"))


def packed_path(cache: Path) -> Path:
    return cache.with_name(cache.name + ".gz")


def unpack(cache: Path) -> None:
    """Add records from the .gz that the working cache is missing."""
    packed = packed_path(cache)
    if not packed.is_file():
        return
    have = set()
    if cache.is_file():
        with cache.open(encoding="utf-8") as f:
            have = {identity(json.loads(line)) for line in f if line.strip()}
    added = 0
    cache.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(packed, "rt", encoding="utf-8") as source, cache.open("a", encoding="utf-8", newline="\n") as out:
        for line in source:
            if line.strip() and identity(json.loads(line)) not in have:
                out.write(line.rstrip("\r\n") + "\n")
                added += 1
    if added:
        print(f"unpacked {added} passages from {packed.name} into {cache.name}", flush=True)


def pack(cache: Path) -> int:
    """Gzip the working cache so it fits on GitHub. Returns the passage count."""
    packed = packed_path(cache)
    tmp = packed.with_name(packed.name + ".tmp")
    count = 0
    with cache.open("rb") as source, tmp.open("wb") as raw, \
            gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0) as out:
        for line in source:
            if line.strip():
                out.write(line.rstrip(b"\r\n") + b"\n")
                count += 1
    os.replace(tmp, packed)
    return count


def report(args) -> None:
    """Print how far along the cache is, plus time and tokens from the run logs."""
    cache = Path(args.out)
    unpack(cache)
    tasks, _ = load_tasks(args)
    cached = P.load_proposition_cache(cache)
    done = sum(t.key(args.model) in cached for t in tasks)
    total = len(tasks)
    rows, runs = [], 0
    for path in sorted(Path(args.log_dir).glob("*/calls.jsonl")):
        part = [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
        runs += bool(part)
        rows += part
    ok = [r for r in rows if r["ok"]]
    # Only count time when a call was actually running (not pauses or gaps between runs).
    active, end = 0.0, 0.0
    for start, stop in sorted((r["started"], r["started"] + r["seconds"]) for r in rows):
        active += max(0.0, stop - max(start, end))
        end = max(end, stop)
    lat = sorted(r["seconds"] for r in ok)
    tokens = [r["tokens"] for r in ok if r.get("tokens")]
    out = {
        "dataset": args.dataset,
        "prompt_version": P.PROMPT_VERSION,
        "passages_generated": done,
        "passages_total": total,
        "passages_left": total - done,
        "runs_logged": runs,
        "calls_ok_in_logs": len(ok),
        "failed_calls_by_kind": dict(Counter(r.get("error_kind") for r in rows if not r["ok"])),
        "active_hours": round(active / 3600, 2),
        "calls_per_minute_while_active": round(len(ok) / active * 60, 1) if active else None,
        "summed_call_hours": round(sum(lat) / 3600, 1),
        "latency_s": {"median": round(lat[len(lat) // 2], 1), "p90": round(lat[int(len(lat) * 0.9)], 1)} if lat else None,
        "peak_simultaneous_calls": max((r["limit"] for r in rows), default=None),
        "tokens_total": sum(tokens),
        "tokens_median_per_call": int(statistics.median(tokens)) if tokens else None,
        "words_in": sum(r["words_in"] for r in ok),
        "words_out": sum(r["words_out"] for r in ok),
        "propositions": sum(r["propositions"] for r in ok),
    }
    print(json.dumps(out, indent=1))


def sysctl(name: str) -> str:
    try:
        return _real_run(["sysctl", "-n", name], capture_output=True, timeout=5).stdout.decode().strip()
    except Exception:
        return ""


class Run:
    def __init__(self, args) -> None:
        self.args = args
        self.model = args.model
        self.generator = P.CodexCliGenerator(args.model, timeout=args.timeout)
        self.cache_path = Path(args.out)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.log_dir = Path(args.log_dir) / stamp
        self.log_dir.mkdir(parents=True, exist_ok=True)

        self.lock = threading.Lock()  # guards files and counters
        self.slots = threading.Condition()  # guards active / limit / paused_until
        self.limit = args.start_concurrency
        self.active = 0
        self.paused_until = 0.0
        self.stop = threading.Event()
        self.tasks: "queue.Queue" = queue.Queue()

        self.done = 0
        self.failed_final: list[str] = []
        self.errors = Counter()
        self.window_ok = 0
        self.window_fail = 0
        self.latencies: list[float] = []
        self.tokens: list[int] = []
        self.words_in = 0
        self.words_out = 0
        self.n_props = 0
        self.limit_history: list[tuple[float, int, str]] = []
        self.peak_active = 0
        self.usage_limit_pauses = 0
        self.pause_log: list[dict] = []
        self.usage_hits: dict[str, float] = {}
        self.last_error = ""
        self.unsynced = 0

        unpack(self.cache_path)
        self.cache_file = self.cache_path.open("a", encoding="utf-8", newline="\n")
        self.calls_file = (self.log_dir / "calls.jsonl").open("a", encoding="utf-8")
        self.progress_file = (self.log_dir / "progress.log").open("a", encoding="utf-8")

    # logging
    def say(self, message: str) -> None:
        line = f"{datetime.now().strftime('%H:%M:%S')} {message}"
        print(line, flush=True)
        self.progress_file.write(line + "\n")
        self.progress_file.flush()

    def log_call(self, **fields) -> None:
        with self.lock:
            self.calls_file.write(json.dumps(fields, ensure_ascii=False) + "\n")
            self.calls_file.flush()

    def set_limit(self, new_limit: int, reason: str) -> None:
        new_limit = max(self.args.min_concurrency, min(self.args.max_concurrency, new_limit))
        with self.slots:
            if new_limit == self.limit:
                return
            old, self.limit = self.limit, new_limit
            self.slots.notify_all()
        self.limit_history.append((time.time(), new_limit, reason))
        self.say(f"concurrency {old} -> {new_limit} ({reason})")

    # one passage
    def work(self) -> None:
        while not self.stop.is_set():
            try:
                task = self.tasks.get(timeout=1)
            except queue.Empty:
                return
            self.one(task)
            self.tasks.task_done()

    def one(self, doc: Task) -> None:
        text = doc.text
        attempt = 0
        while attempt < MAX_ATTEMPTS:
            attempt += 1
            with self.slots:
                while (self.active >= self.limit or time.time() < self.paused_until) and not self.stop.is_set():
                    self.slots.wait(timeout=1)
                if self.stop.is_set():
                    return
                self.active += 1
                self.peak_active = max(self.peak_active, self.active)
                limit_now = self.limit
            started = time.time()
            _thread.stderr = b""
            error = kind = None
            props = None
            try:
                props = P._validate_propositions(self.generator.generate(doc.title, doc.section, text))
            except (RuntimeError, ValueError) as exc:
                error, kind = str(exc)[-400:], classify(exc, getattr(_thread, "stderr", b""), text)
            finally:
                seconds = time.time() - started
                with self.slots:
                    self.active -= 1
                    self.slots.notify()
            match = TOKENS.search(getattr(_thread, "stderr", b"") or b"")
            tokens = int(match.group(1).replace(b",", b"")) if match else None
            # codex sometimes falls back to another model at a limit; don't save that output.
            used = MODEL_LINE.search(getattr(_thread, "stderr", b"") or b"")
            if props is not None and used and used.group(1).decode("utf-8", "replace").strip() != self.model:
                props = None
                error, kind = f"CLI answered with model {used.group(1)!r} instead of {self.model}", "usage_limit"

            if props is not None:
                record = {
                    "schema_version": P.SCHEMA_VERSION,
                    "prompt_version": P.PROMPT_VERSION,
                    "model": self.model,
                    "generated_at": now_iso(),
                    "paper_id": doc.paper_id,
                    "pid": doc.pid,
                    "paper_title": doc.title,
                    "section": doc.section,
                    "source_sha256": P._source_hash(text),
                    "context_sha256": P._generation_hash(doc.title, doc.section, text),
                    "source_text": text,
                    "propositions": props,
                }
                w_in, w_out = len(text.split()), sum(len(p.split()) for p in props)
                with self.lock:
                    self.cache_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                    self.cache_file.flush()
                    self.unsynced += 1
                    if self.unsynced >= 200:
                        os.fsync(self.cache_file.fileno())
                        self.unsynced = 0
                    self.done += 1
                    self.window_ok += 1
                    self.latencies.append(seconds)
                    if tokens is not None:
                        self.tokens.append(tokens)
                    self.words_in += w_in
                    self.words_out += w_out
                    self.n_props += len(props)
                self.log_call(
                    id=doc.label, ok=True, attempt=attempt, started=started, seconds=round(seconds, 3),
                    limit=limit_now, tokens=tokens, words_in=w_in, words_out=w_out, propositions=len(props),
                )
                return

            with self.lock:
                self.errors[kind] += 1
                self.last_error = f"{kind}: {error[-200:]}"
                if kind != "usage_limit":
                    self.window_fail += 1
            self.log_call(
                id=doc.label, ok=False, attempt=attempt, started=started, seconds=round(seconds, 3),
                limit=limit_now, tokens=tokens, error_kind=kind, error=error,
            )
            if kind == "usage_limit":
                # One hit could be a fluke, so only pause once a few passages report it.
                with self.lock:
                    self.usage_hits[doc.label] = time.time()
                    recent = sum(1 for t in self.usage_hits.values() if time.time() - t < 120)
                confirmed = recent >= min(3, self.limit) or time.time() < self.paused_until
            if kind == "usage_limit" and confirmed:
                attempt -= 1  # waiting out a limit doesn't count as an attempt
                pauses = self.pause(f"usage limit reported: {error[-160:]}")
                if pauses and self.args.max_usage_pauses and pauses >= self.args.max_usage_pauses:
                    self.say("usage limit persists; stopping. Rerun the same command later to resume.")
                    self.stop.set()
                    return
                continue  # the top of the loop waits until the pause is over
            time.sleep(min(60.0, 2.0 ** attempt) * (0.5 + random.random()))
        with self.lock:
            self.failed_final.append(doc.label)

    def pause(self, reason: str):
        """Stop starting new calls for --usage-pause seconds. Returns the pause number, or None if already paused."""
        with self.slots:
            if time.time() < self.paused_until:
                return None
            self.usage_limit_pauses += 1
            self.paused_until = time.time() + self.args.usage_pause
            pauses = self.usage_limit_pauses
        self.pause_log.append({"at": now_iso(), "seconds": self.args.usage_pause, "reason": reason[:300]})
        until = datetime.fromtimestamp(self.paused_until).strftime("%H:%M:%S")
        self.say(f"PAUSE {pauses}: no new calls until {until} ({reason})")
        return pauses

    # concurrency controller
    def control(self, total: int, already: int, t0: float) -> None:
        """Try more calls at once while it helps; back off when calls fail."""
        base_limit, base_rate = self.limit, 0.0
        probing = False
        cooldown = 1  # let the first window fill before judging
        ncpu = os.cpu_count() or 8
        while not self.stop.is_set():
            time.sleep(WINDOW_S)
            with self.lock:
                ok, fail = self.window_ok, self.window_fail
                self.window_ok = self.window_fail = 0
                done = self.done
            rate = ok / WINDOW_S
            fail_rate = fail / max(ok + fail, 1)
            load = load_average()
            left = total - already - done
            eta = left / rate / 60 if rate > 0 else float("inf")
            self.say(
                f"done {already + done}/{total} | {rate * 60:.0f} calls/min | limit {self.limit} active {self.active} | "
                f"failed {fail} ({fail_rate:.0%}) | load {load:.1f} | ETA {eta:.0f} min"
            )
            if left <= 0:
                return
            if time.time() < self.paused_until:
                continue
            if ok + fail >= 20 and fail_rate >= 0.90:
                # Almost everything is failing, so we're probably blocked. Wait instead of shrinking.
                self.pause(f"{fail_rate:.0%} of {ok + fail} calls failed; last error {self.last_error}")
                continue
            if fail_rate > 0.10:
                self.set_limit(int(self.limit * 0.6), f"{fail_rate:.0%} of calls failed")
                base_limit, base_rate, probing, cooldown = self.limit, 0.0, False, 4
                continue
            if cooldown > 0:
                cooldown -= 1
                if cooldown == 0:
                    base_limit, base_rate = self.limit, rate
                continue
            if probing:
                if rate >= base_rate * 1.05 and load < ncpu * 3:
                    base_limit, base_rate = self.limit, rate  # the raise paid off; try another
                else:
                    self.set_limit(base_limit, f"no gain at {self.limit} ({rate * 60:.0f} vs {base_rate * 60:.0f} calls/min)")
                    probing, cooldown = False, 12  # hold for a while before probing again
                    continue
            else:
                base_limit, base_rate = self.limit, max(rate, base_rate)
            if self.limit < self.args.max_concurrency:
                self.set_limit(math.ceil(self.limit * 1.5), "probing for more throughput")
                probing = True
            else:
                probing = False

    # main
    def main(self) -> None:
        args = self.args
        # Each call holds a few pipes, so raise the open-file limit (the default 256 is too low).
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE) if resource else (0, 0)
        for wanted in (16384, 10240, 4096) if resource else ():
            if hard != resource.RLIM_INFINITY:
                wanted = min(wanted, hard)
            try:
                resource.setrlimit(resource.RLIMIT_NOFILE, (wanted, hard))
                break
            except (ValueError, OSError):
                continue

        def request_stop(signum, frame) -> None:
            if not self.stop.is_set():
                self.say(f"signal {signum} received; letting running calls finish, then writing the summary")
            self.stop.set()

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)

        tasks, info = load_tasks(args)
        cache = P.load_proposition_cache(self.cache_path)
        todo = [t for t in tasks if t.key(self.model) not in cache]
        already = len(tasks) - len(todo)
        random.Random(args.seed).shuffle(todo)  # shuffled so the speed estimate isn't skewed by where we are in the corpus
        if args.limit_docs:
            todo = todo[: args.limit_docs]
        total = len(tasks) if not args.limit_docs else already + len(todo)

        codex_version = _real_run(["codex", "--version"], capture_output=True).stdout.decode().strip()
        meta = {
            "started_at": now_iso(),
            "host": platform.node(),
            "cpu": sysctl("machdep.cpu.brand_string") or platform.processor(),
            "cpu_cores": os.cpu_count(),
            "memory_gb": round(int(sysctl("hw.memsize") or 0) / 2**30) or None,
            "os": platform.platform(),
            "python": platform.python_version(),
            "codex_cli": codex_version,
            "model": self.model,
            "prompt_version": P.PROMPT_VERSION,
            "dataset": args.dataset,
            "generator": "ragsys.propositions.CodexCliGenerator, one passage per call",
            "codex_flags": "--ask-for-approval never exec --model <model> --ephemeral --ignore-user-config "
                           "--sandbox read-only --skip-git-repo-check --output-schema --output-last-message",
            "call_timeout_s": args.timeout,
            **info,
            "passages": len(tasks),
            "already_cached": already,
            "to_generate_this_run": len(todo),
            "start_concurrency": args.start_concurrency,
            "max_concurrency": args.max_concurrency,
            "open_file_limit": resource.getrlimit(resource.RLIMIT_NOFILE)[0] if resource else None,
            "cache": str(self.cache_path),
        }
        (self.log_dir / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        self.say(f"{len(todo)} passages to generate ({already} cached, {info['empty_documents_skipped']} empty skipped); logs in {self.log_dir}")
        if not todo:
            return

        for d in todo:
            self.tasks.put(d)
        self.limit_history.append((time.time(), self.limit, "start"))
        t0 = time.time()
        workers = [threading.Thread(target=self.work, daemon=True) for _ in range(args.max_concurrency)]
        for w in workers:
            w.start()
        controller = threading.Thread(target=self.control, args=(total, already, t0), daemon=True)
        controller.start()
        try:
            for w in workers:
                while w.is_alive():
                    w.join(timeout=1)
        except KeyboardInterrupt:
            self.say("interrupted; finishing")
            self.stop.set()
        wall = time.time() - t0
        self.stop.set()

        with self.lock:
            os.fsync(self.cache_file.fileno())
        lat = sorted(self.latencies)

        def pct(p: float) -> float | None:
            return round(lat[min(len(lat) - 1, int(p * len(lat)))], 2) if lat else None

        # Average concurrency limit over the run, weighted by time.
        points = self.limit_history + [(time.time(), self.limit, "end")]
        weighted = sum((b[0] - a[0]) * a[1] for a, b in zip(points, points[1:]))
        summary = {
            "finished_at": now_iso(),
            "complete": not self.failed_final and self.tasks.empty() and self.done == len(todo),
            "wall_seconds": round(wall, 1),
            "wall_hours": round(wall / 3600, 3),
            "generated_this_run": self.done,
            "total_in_cache": already + self.done,
            "calls_per_minute_overall": round(self.done / wall * 60, 1) if wall else None,
            "summed_call_seconds": round(sum(lat), 1),
            "speedup_over_one_at_a_time": round(sum(lat) / wall, 1) if wall else None,
            "latency_s": {"mean": round(statistics.mean(lat), 2) if lat else None, "median": pct(0.5),
                          "p90": pct(0.9), "p99": pct(0.99), "max": round(lat[-1], 2) if lat else None},
            "concurrency": {"peak_simultaneous_calls": self.peak_active, "final_limit": self.limit,
                            "time_weighted_mean_limit": round(weighted / max(points[-1][0] - points[0][0], 1e-9), 1),
                            "history": [{"t_s": round(t - t0, 1), "limit": n, "reason": r} for t, n, r in self.limit_history]},
            "failed_calls_by_kind": dict(self.errors),
            "passages_failed_after_retries": self.failed_final,
            "usage_limit_pauses": self.usage_limit_pauses,
            "paused_seconds": sum(p["seconds"] for p in self.pause_log),
            "pauses": self.pause_log,
            "tokens": {"calls_with_count": len(self.tokens), "total": sum(self.tokens),
                       "median_per_call": int(statistics.median(self.tokens)) if self.tokens else None},
            "words_in": self.words_in,
            "words_out": self.words_out,
            "propositions": self.n_props,
            "propositions_per_passage": round(self.n_props / self.done, 2) if self.done else None,
        }
        (self.log_dir / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
        self.cache_file.flush()
        if args.dataset == "fiqa":  # only the FiQA cache is too big for GitHub as plain JSONL
            packed = pack(self.cache_path)
            self.say(f"packed {packed} passages into {packed_path(self.cache_path).name}; commit that file to hand the work on")
        self.say(
            f"FINISHED: {self.done} generated in {wall / 60:.1f} min ({summary['calls_per_minute_overall']} calls/min), "
            f"{len(self.failed_final)} passages failed, peak {self.peak_active} simultaneous calls; summary in {self.log_dir}/summary.json"
        )


def parse() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", choices=("fiqa", "qasper"), default="fiqa")
    ap.add_argument("--sample", default=str(ROOT / "data" / "samples" / "qasper_test_600_seed42.json"),
                    help="QASPER sample; propositions are generated for every paper its questions refer to")
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", default=None, help="proposition cache (default under data/propositions/, by dataset)")
    ap.add_argument("--log-dir", default=None, help="default logs/<dataset>_<prompt version>/")
    ap.add_argument("--only-ids-file", default=None,
                    help="text file of FiQA passage ids or QASPER paper ids, one per line, to restrict the run to")
    ap.add_argument("--timeout", type=float, default=120, help="per-call timeout in seconds (the repository default)")
    ap.add_argument("--start-concurrency", type=int, default=24)
    ap.add_argument("--min-concurrency", type=int, default=4)
    ap.add_argument("--max-concurrency", type=int, default=256)
    ap.add_argument("--limit-docs", type=int, default=None, help="generate at most this many passages (for a test run)")
    ap.add_argument("--usage-pause", type=int, default=600, help="seconds to pause when the CLI reports a usage limit")
    ap.add_argument("--max-usage-pauses", type=int, default=0,
                    help="stop after this many usage-limit pauses (0 = keep waiting until the limit lifts)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--report", action="store_true", help="print progress and time spent so far, then exit")
    args = ap.parse_args()
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", args.model).strip("-") or "model"
    first = P.PROMPT_VERSION == "propositions-v1"  # the first FiQA run keeps its original file and log names
    if args.out is None:
        if args.dataset == "qasper":  # QASPER keeps all prompt versions in one file, like generate_propositions.py
            name = f"{Path(args.sample).stem}.{safe}.jsonl"
        else:
            name = f"fiqa_corpus.{safe}.jsonl" if first else f"fiqa_corpus.{safe}.{P.PROMPT_VERSION}.jsonl"
        args.out = str(ROOT / "data" / "propositions" / name)
    if args.log_dir is None:
        folder = "fiqa_propositions" if args.dataset == "fiqa" and first else f"{args.dataset}_{P.PROMPT_VERSION}"
        args.log_dir = str(ROOT / "logs" / folder)
    return args


if __name__ == "__main__":
    arguments = parse()
    if arguments.report:
        report(arguments)
    else:
        Run(arguments).main()
