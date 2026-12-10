"""Isolated broker publisher adapter with private poller thread and end-to-end deadline."""

import threading
import time
from typing import Any, Callable, Dict, List, Optional, Protocol, Tuple


class StreamPublisher(Protocol):
    def publish_batch(
        self, topic: str, messages: List[Tuple[bytes, bytes]], timeout_sec: float
    ) -> List[str]: ...

    def close(self) -> None: ...


class KafkaStreamPublisher:
    """Owns one producer client, one dedicated poller thread, and bounded barrier waits."""

    def __init__(
        self,
        producer: Any,
        *,
        name: str,
        flush_timeout_sec: float = 5.0,
        poll_interval_sec: float = 0.01,
        monotonic: Callable[[], float] = time.monotonic,
        start_poller: bool = True,
    ) -> None:
        self._producer = producer
        self._flush_timeout_sec = flush_timeout_sec
        self._poll_interval_sec = poll_interval_sec
        self._monotonic = monotonic
        self._stop = threading.Event()
        self._poller: Optional[threading.Thread] = None
        if start_poller:
            self._poller = threading.Thread(target=self._poll_loop, daemon=True, name=name)
            self._poller.start()

    @classmethod
    def from_config(
        cls, config: Dict[str, Any], *, name: str, flush_timeout_sec: float = 5.0
    ) -> "KafkaStreamPublisher":
        from confluent_kafka import Producer

        return cls(Producer(config), name=name, flush_timeout_sec=flush_timeout_sec)

    def _poll_loop(self) -> None:
        while not self._stop.is_set():
            self._producer.poll(self._poll_interval_sec)

    def publish_batch(
        self, topic: str, messages: List[Tuple[bytes, bytes]], timeout_sec: float
    ) -> List[str]:
        if not messages:
            return []

        deadline = self._monotonic() + timeout_sec
        done = threading.Event()
        lock = threading.Lock()
        remaining_count = [len(messages)]
        errors: List[str] = []

        def on_delivery(err: Any, _msg: Any) -> None:
            with lock:
                if err is not None:
                    errors.append(str(err))
                remaining_count[0] -= 1
                if remaining_count[0] <= 0:
                    done.set()

        for key_bytes, val_bytes in messages:
            while True:
                try:
                    self._producer.produce(topic=topic, key=key_bytes, value=val_bytes, callback=on_delivery)
                    break
                except BufferError:
                    rem = deadline - self._monotonic()
                    if rem <= 0:
                        with lock:
                            errors.append(
                                f"Broker producer queue full; barrier timed out ({remaining_count[0]} pending)"
                            )
                            return list(errors)
                    self._producer.poll(min(0.05, rem))

        self._producer.poll(0)
        wait_rem = max(0.0, deadline - self._monotonic())
        if not done.wait(timeout=wait_rem):
            with lock:
                if remaining_count[0] > 0:
                    errors.append(f"Broker durability barrier timed out ({remaining_count[0]} pending)")
        with lock:
            return list(errors)

    def close(self) -> None:
        self._stop.set()
        if self._poller is not None:
            self._poller.join(timeout=2.0)
        self._producer.flush(self._flush_timeout_sec)
