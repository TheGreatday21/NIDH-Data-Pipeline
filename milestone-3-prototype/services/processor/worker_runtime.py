"""Shared Barrier #2 transactional stream-worker runtime (zero runtime coupling across processes)."""

import base64
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
import fcntl
import json
import os
import signal
import time
from typing import Any, Callable, Dict, List, Optional, Protocol, Tuple, Type

LabelKey = Tuple[str, Tuple[Tuple[str, str], ...]]


@dataclass
class BatchOutcome:
    """Deferred side effects returned by a batch handler and flushed only post-commit."""

    counters: Dict[LabelKey, int] = field(default_factory=lambda: defaultdict(int))
    notifications: List[Dict[str, Any]] = field(default_factory=list)
    poison: List[Dict[str, Any]] = field(default_factory=list)
    commit_seconds: float = 0.0

    def inc(self, metric: str, amount: int = 1, **labels: str) -> None:
        if amount:
            key = (metric, tuple(sorted(labels.items())))
            self.counters[key] += amount


@dataclass(frozen=True)
class StreamWorkerConfig:
    name: str
    topic: str
    batch_size: int = 200
    poll_timeout_sec: float = 0.2
    lag_interval_sec: float = 5.0
    max_transient_retries: int = 8
    max_connection_retries: int = 0
    max_transient_backoff_sec: float = 1.0
    max_connection_backoff_sec: float = 3.0


class BatchConsumer(Protocol):
    def poll_batch(self, max_messages: int, timeout_sec: float) -> List[bytes]: ...
    def commit(self) -> None: ...
    def close(self) -> None: ...


class TransactionRunner(Protocol):
    def run(self, fn: Callable[[Any], BatchOutcome]) -> BatchOutcome: ...
    def reset(self) -> None: ...
    def close(self) -> None: ...


class JsonlSink(Protocol):
    def write_many(self, entries: List[Dict[str, Any]]) -> None: ...


class LockedJsonlSink:
    """Appends JSON lines under an exclusive flock so multiple containers never interleave output."""

    def __init__(self, path: str) -> None:
        self._path = path

    def write_many(self, entries: List[Dict[str, Any]]) -> None:
        if not entries:
            return
        parent = os.path.dirname(self._path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        lines = "".join(json.dumps(entry, default=str) + "\n" for entry in entries)
        with open(self._path, "a", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                fh.write(lines)
                fh.flush()
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def install_shutdown_flag() -> Callable[[], bool]:
    state = {"running": True}

    def _stop(_signum: int, _frame: Any) -> None:
        state["running"] = False

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    return lambda: state["running"]


def update_kafka_lag(
    consumer: Any,
    topic: str,
    on_partition: Callable[[str, str, int], None],
    on_total: Callable[[str, int], None],
) -> None:
    try:
        assignment = consumer.assignment()
        if not assignment:
            return
        committed = consumer.committed(assignment, timeout=2.0)
        total_lag = 0
        for tp in committed:
            low, high = consumer.get_watermark_offsets(tp, timeout=2.0, cached=False)
            pos = tp.offset if tp.offset >= 0 else low
            lag = max(0, high - pos)
            on_partition(tp.topic, str(tp.partition), lag)
            total_lag += lag
        on_total(topic, total_lag)
    except Exception:
        pass


class KafkaBatchConsumer:
    """Thin adapter around a subscribed confluent_kafka Consumer with synchronous offset commits."""

    def __init__(self, consumer: Any, *, name: str, eof_code: Any) -> None:
        self.raw = consumer
        self._name = name
        self._eof_code = eof_code

    def poll_batch(self, max_messages: int, timeout_sec: float) -> List[bytes]:
        msgs = self.raw.consume(num_messages=max_messages, timeout=timeout_sec)
        out: List[bytes] = []
        for msg in msgs:
            if msg is None:
                continue
            err = msg.error()
            if err is not None:
                if err.code() != self._eof_code:
                    print(f"[{self._name}] Kafka error: {err}", flush=True)
                continue
            out.append(msg.value())
        return out

    def commit(self) -> None:
        self.raw.commit(asynchronous=False)

    def close(self) -> None:
        self.raw.close()


class CockroachTxRunner:
    """Manages lazy reconnect and transaction scoping for a stream processor store adapter."""

    def __init__(
        self,
        *,
        name: str,
        connect_fn: Callable[[], Any],
        store_factory: Callable[[Any], Any],
        is_running: Callable[[], bool],
    ) -> None:
        self._name = name
        self._connect_fn = connect_fn
        self._store_factory = store_factory
        self._is_running = is_running
        self._conn: Any = None

    def _ensure_conn(self) -> Any:
        while self._conn is None or self._conn.closed:
            if not self._is_running():
                raise SystemExit(0)
            try:
                self._conn = self._connect_fn()
            except Exception as exc:
                print(f"[{self._name}] Waiting for CockroachDB ({exc})...", flush=True)
                time.sleep(2.0)
        return self._conn

    def run(self, fn: Callable[[Any], BatchOutcome]) -> BatchOutcome:
        conn = self._ensure_conn()
        with conn.transaction():
            with conn.cursor() as cur:
                return fn(self._store_factory(cur))

    def reset(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def close(self) -> None:
        self.reset()


def build_poison_batch_entry(
    stream_name: str, topic: str, reason: str, raw_messages: List[bytes], now: datetime
) -> Dict[str, Any]:
    return {
        "ts_utc": now.isoformat(),
        "stream": stream_name,
        "topic": topic,
        "reason": reason,
        "batch_size": len(raw_messages),
        "messages_b64": [base64.b64encode(raw).decode("ascii") for raw in raw_messages],
    }


def make_notification(
    *,
    ts_utc: str,
    stream: str,
    alert_type: str,
    target_ref: str,
    facility_id: str,
    district_id: str,
    message: str,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    entry: Dict[str, Any] = {
        "ts_utc": ts_utc,
        "stream": stream,
        "alert_type": alert_type,
        "target_ref": target_ref,
        "facility_id": facility_id,
        "district_id": district_id,
        "message": message,
    }
    if extra:
        entry.update(extra)
    return entry


class StreamWorkerRuntime:
    """Enforces Barrier #2: DB commit and poison write finish before synchronous offset commit."""

    def __init__(
        self,
        *,
        config: StreamWorkerConfig,
        consumer: BatchConsumer,
        tx_runner: TransactionRunner,
        handler: Callable[[List[bytes], Any, datetime], BatchOutcome],
        notification_sink: JsonlSink,
        poison_sink: JsonlSink,
        apply_metrics: Callable[[BatchOutcome], None] = lambda _o: None,
        lag_updater: Callable[[], None] = lambda: None,
        retryable_tx_errors: Tuple[Type[BaseException], ...] = (),
        connection_errors: Tuple[Type[BaseException], ...] = (),
        is_running: Callable[[], bool] = lambda: True,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        monotonic: Callable[[], float] = time.monotonic,
        perf_counter: Callable[[], float] = time.perf_counter,
        sleep_fn: Callable[[float], None] = time.sleep,
        log_fn: Callable[[str], None] = lambda msg: print(msg, flush=True),
    ) -> None:
        self._cfg = config
        self._consumer = consumer
        self._tx_runner = tx_runner
        self._handler = handler
        self._notification_sink = notification_sink
        self._poison_sink = poison_sink
        self._apply_metrics = apply_metrics
        self._lag_updater = lag_updater
        self._retryable_tx_errors = retryable_tx_errors
        self._connection_errors = connection_errors
        self._is_running = is_running
        self._clock = clock
        self._monotonic = monotonic
        self._perf_counter = perf_counter
        self._sleep = sleep_fn
        self._log = log_fn
        self._last_lag_check = float("-inf")

    def _quarantine_batch(self, raw_messages: List[bytes], reason: str, batch_now: datetime) -> str:
        entry = build_poison_batch_entry(self._cfg.name, self._cfg.topic, reason, raw_messages, batch_now)
        self._poison_sink.write_many([entry])
        self._consumer.commit()
        outcome = BatchOutcome()
        outcome.inc("poison_batches", 1)
        self._apply_metrics(outcome)
        self._log(f"[{self._cfg.name}] Quarantined batch ({len(raw_messages)} items): {reason}")
        return "quarantined"

    def process_batch(self, raw_messages: List[bytes]) -> str:
        batch_now = self._clock()
        tx_attempts = 0
        conn_attempts = 0

        while self._is_running():
            started = self._perf_counter()
            try:
                outcome = self._tx_runner.run(lambda store: self._handler(raw_messages, store, batch_now))
                outcome.commit_seconds = self._perf_counter() - started
                if outcome.poison:
                    self._poison_sink.write_many(outcome.poison)
                self._consumer.commit()
                self._apply_metrics(outcome)
                if outcome.notifications:
                    self._notification_sink.write_many(outcome.notifications)
                return "committed"
            except Exception as exc:
                if self._retryable_tx_errors and isinstance(exc, self._retryable_tx_errors):
                    tx_attempts += 1
                    if tx_attempts > self._cfg.max_transient_retries:
                        return self._quarantine_batch(
                            raw_messages,
                            f"Transient retries exhausted ({tx_attempts - 1}): {type(exc).__name__}: {exc}",
                            batch_now,
                        )
                    self._sleep(min(0.05 * tx_attempts, self._cfg.max_transient_backoff_sec))
                    continue
                if self._connection_errors and isinstance(exc, self._connection_errors):
                    conn_attempts += 1
                    self._log(f"[{self._cfg.name}] DB connection lost ({exc}); failing over...")
                    self._tx_runner.reset()
                    if self._cfg.max_connection_retries and conn_attempts > self._cfg.max_connection_retries:
                        raise
                    self._sleep(min(0.5 * conn_attempts, self._cfg.max_connection_backoff_sec))
                    continue
                return self._quarantine_batch(
                    raw_messages,
                    f"Non-retryable error: {type(exc).__name__}: {exc}",
                    batch_now,
                )
        return "stopped"

    def process_once(self) -> str:
        now_mono = self._monotonic()
        if now_mono - self._last_lag_check >= self._cfg.lag_interval_sec:
            self._lag_updater()
            self._last_lag_check = now_mono

        raw_messages = self._consumer.poll_batch(self._cfg.batch_size, self._cfg.poll_timeout_sec)
        if not raw_messages:
            return "idle"
        return self.process_batch(raw_messages)

    def run_forever(self) -> None:
        try:
            while self._is_running():
                self.process_once()
        finally:
            try:
                self._consumer.close()
            finally:
                self._tx_runner.close()
