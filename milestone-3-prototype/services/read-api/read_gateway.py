"""Fail-closed Coverage View read module with bounded single-flight cache and forced audit logging."""

from contextlib import contextmanager
from dataclasses import dataclass
import json
import queue
import threading
import time
from typing import Any, Callable, Dict, FrozenSet, Iterator, List, Optional, Protocol, Tuple

ROLE_ANALYST = "NATIONAL_ANALYST"
ROLE_OFFICER = "DISTRICT_OFFICER"
ROLE_PUBLIC = "PUBLIC_VIEWER"

_AGGREGATE_ROLES: FrozenSet[str] = frozenset((ROLE_ANALYST, ROLE_OFFICER, ROLE_PUBLIC))
_OPERATIONAL_ROLES: FrozenSet[str] = frozenset((ROLE_ANALYST, ROLE_OFFICER))
_ANALYST_ONLY: FrozenSet[str] = frozenset((ROLE_ANALYST,))


@dataclass(frozen=True)
class Actor:
    actor_id: str
    role: str
    district_id: Optional[str] = None


@dataclass(frozen=True)
class AuditEntry:
    actor_id: str
    role: str
    district_scope: Optional[str]
    endpoint: str
    rows_returned: int


class AccessDeniedError(Exception):
    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class ReadStore(Protocol):
    def fetch_national_summary(self) -> Dict[str, Any]: ...
    def fetch_districts(self, *, district_id: Optional[str], limit: int) -> List[Dict[str, Any]]: ...
    def fetch_district_detail(self, district_id: str) -> List[Dict[str, Any]]: ...
    def fetch_facilities(
        self, *, district_id: Optional[str], cursor: Optional[str], limit: int
    ) -> List[Dict[str, Any]]: ...
    def fetch_rejects(self, limit: int) -> Tuple[Dict[str, int], List[Dict[str, Any]]]: ...
    def fetch_cold_chain_alerts(self, *, district_id: Optional[str], limit: int) -> List[Dict[str, Any]]: ...
    def fetch_audit_logs(self, limit: int) -> List[Dict[str, Any]]: ...


class CacheAdapter(Protocol):
    def get(self, key: str) -> Optional[str]: ...
    def setex(self, key: str, ttl_sec: int, value: str) -> None: ...


class AuditSink(Protocol):
    def record(self, entry: AuditEntry) -> None: ...


class ReadMetrics(Protocol):
    def inc_request(self, endpoint: str, role: str, status: str) -> None: ...
    def observe_latency(self, endpoint: str, seconds: float) -> None: ...
    def inc_cache_hit(self, key_prefix: str) -> None: ...
    def inc_cache_miss(self, key_prefix: str) -> None: ...


class _NullMetrics:
    def inc_request(self, endpoint: str, role: str, status: str) -> None:
        pass

    def observe_latency(self, endpoint: str, seconds: float) -> None:
        pass

    def inc_cache_hit(self, key_prefix: str) -> None:
        pass

    def inc_cache_miss(self, key_prefix: str) -> None:
        pass


class BoundedKeyLocks:
    """Reference-counted per-key locks so unused cache keys are evicted immediately."""

    def __init__(self) -> None:
        self._meta = threading.Lock()
        self._entries: Dict[str, List[Any]] = {}

    @contextmanager
    def acquire(self, key: str) -> Iterator[None]:
        with self._meta:
            entry = self._entries.get(key)
            if entry is None:
                entry = [threading.Lock(), 0]
                self._entries[key] = entry
            entry[1] += 1
        lock: threading.Lock = entry[0]
        lock.acquire()
        try:
            yield
        finally:
            lock.release()
            with self._meta:
                entry[1] -= 1
                if entry[1] == 0:
                    del self._entries[key]

    def active_count(self) -> int:
        with self._meta:
            return len(self._entries)


class QueuedAuditSink:
    """Async batched Read Audit Log sink that counts queue overflows and drains on close."""

    def __init__(
        self,
        writer: Callable[[List[Tuple[Any, ...]]], None],
        *,
        maxsize: int = 10000,
        batch_size: int = 50,
        poll_timeout_sec: float = 0.5,
        on_written: Callable[[int], None] = lambda _n: None,
        on_dropped: Callable[[], None] = lambda: None,
        on_error: Callable[[Exception], None] = lambda _exc: None,
    ) -> None:
        self._writer = writer
        self._batch_size = batch_size
        self._poll_timeout_sec = poll_timeout_sec
        self._on_written = on_written
        self._on_dropped = on_dropped
        self._on_error = on_error
        self._queue: "queue.Queue[Tuple[Any, ...]]" = queue.Queue(maxsize=maxsize)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="audit-logger")
        self._thread.start()

    def record(self, entry: AuditEntry) -> None:
        row = (entry.actor_id, entry.role, entry.district_scope, entry.endpoint, entry.rows_returned)
        try:
            self._queue.put_nowait(row)
        except queue.Full:
            self._on_dropped()

    def _drain_batch(self, block: bool) -> List[Tuple[Any, ...]]:
        batch: List[Tuple[Any, ...]] = []
        try:
            first = self._queue.get(timeout=self._poll_timeout_sec) if block else self._queue.get_nowait()
            batch.append(first)
        except queue.Empty:
            return batch
        while len(batch) < self._batch_size:
            try:
                batch.append(self._queue.get_nowait())
            except queue.Empty:
                break
        return batch

    def _flush(self, batch: List[Tuple[Any, ...]]) -> None:
        if not batch:
            return
        try:
            self._writer(batch)
            self._on_written(len(batch))
        except Exception as exc:
            self._on_error(exc)

    def _run(self) -> None:
        while not self._stop.is_set() or not self._queue.empty():
            batch = self._drain_batch(block=not self._stop.is_set())
            self._flush(batch)

    def close(self, timeout_sec: float = 3.0) -> None:
        self._stop.set()
        self._thread.join(timeout=timeout_sec)


class ReadGateway:
    """Single authorized seam enforcing fail-closed roles, District scoping, caching, and auditing."""

    def __init__(
        self,
        *,
        store: ReadStore,
        cache: Optional[CacheAdapter],
        audit: AuditSink,
        cache_ttl_sec: int = 20,
        metrics: Optional[ReadMetrics] = None,
        perf_counter: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._store = store
        self._cache = cache
        self._audit = audit
        self._cache_ttl_sec = cache_ttl_sec
        self._metrics: ReadMetrics = metrics or _NullMetrics()
        self._perf_counter = perf_counter
        self.locks = BoundedKeyLocks()

    def _authorize(
        self,
        actor: Actor,
        allowed_roles: FrozenSet[str],
        requested_district: Optional[str] = None,
        deny_detail: str = "RBAC denied for role",
    ) -> Optional[str]:
        if actor.role not in allowed_roles:
            raise AccessDeniedError(deny_detail)
        if actor.role == ROLE_OFFICER:
            if not actor.district_id:
                raise AccessDeniedError("RBAC denied: DISTRICT_OFFICER missing assigned district")
            if requested_district and requested_district != actor.district_id:
                raise AccessDeniedError(
                    f"RBAC denied: DISTRICT_OFFICER for {actor.district_id} cannot access {requested_district}"
                )
            return actor.district_id
        return requested_district

    def _cache_get(self, cache_key: str, key_prefix: str) -> Tuple[Any, bool]:
        if self._cache is None:
            return None, False
        try:
            raw = self._cache.get(cache_key)
            if raw is None:
                return None, False
            decoded = json.loads(raw)
        except Exception:
            return None, False
        self._metrics.inc_cache_hit(key_prefix)
        return decoded, True

    def _cached_fetch(self, cache_key: str, key_prefix: str, loader: Callable[[], Any]) -> Tuple[Any, bool]:
        cached, hit = self._cache_get(cache_key, key_prefix)
        if hit:
            return cached, True

        with self.locks.acquire(cache_key):
            cached, hit = self._cache_get(cache_key, key_prefix)
            if hit:
                return cached, True
            self._metrics.inc_cache_miss(key_prefix)
            data = loader()
            if self._cache is not None:
                try:
                    self._cache.setex(cache_key, self._cache_ttl_sec, json.dumps(data, default=str))
                except Exception:
                    pass
            return data, False

    def _execute(
        self,
        *,
        actor: Actor,
        endpoint: str,
        path: str,
        allowed_roles: FrozenSet[str],
        requested_district: Optional[str],
        deny_detail: str,
        default_audit_scope: str,
        runner: Callable[[Optional[str]], Tuple[Dict[str, Any], int, str]],
    ) -> Dict[str, Any]:
        started = self._perf_counter()
        try:
            effective_district = self._authorize(actor, allowed_roles, requested_district, deny_detail)
        except AccessDeniedError:
            denied_target = requested_district or default_audit_scope
            self._audit.record(AuditEntry(actor.actor_id, actor.role, f"DENIED:{denied_target}", path, 0))
            self._metrics.observe_latency(endpoint, self._perf_counter() - started)
            self._metrics.inc_request(endpoint, actor.role, "403")
            raise

        body, row_count, audit_scope = runner(effective_district)
        self._audit.record(AuditEntry(actor.actor_id, actor.role, audit_scope, path, row_count))
        self._metrics.observe_latency(endpoint, self._perf_counter() - started)
        self._metrics.inc_request(endpoint, actor.role, "200")
        return body

    def national_summary(self, actor: Actor) -> Dict[str, Any]:
        def _run(effective_district: Optional[str]) -> Tuple[Dict[str, Any], int, str]:
            data, hit = self._cached_fetch(
                "nidh:national_summary", "national", self._store.fetch_national_summary
            )
            return {**data, "cache_hit": hit, "role": actor.role}, len(data["by_vaccine_dose"]), effective_district or "NATIONAL"

        return self._execute(
            actor=actor,
            endpoint="national",
            path="/v1/dashboard/national",
            allowed_roles=_AGGREGATE_ROLES,
            requested_district=None,
            deny_detail="RBAC denied: unknown role cannot read national summary",
            default_audit_scope="NATIONAL",
            runner=_run,
        )

    def list_districts(self, actor: Actor, *, limit: int = 25) -> Dict[str, Any]:
        def _run(effective_district: Optional[str]) -> Tuple[Dict[str, Any], int, str]:
            scope = effective_district or "ALL"
            items, hit = self._cached_fetch(
                f"nidh:districts:{scope}:{limit}",
                "districts",
                lambda: self._store.fetch_districts(district_id=effective_district, limit=limit),
            )
            return {"scope": scope, "count": len(items), "cache_hit": hit, "districts": items}, len(items), scope

        return self._execute(
            actor=actor,
            endpoint="districts",
            path="/v1/dashboard/districts",
            allowed_roles=_AGGREGATE_ROLES,
            requested_district=None,
            deny_detail="RBAC denied: unknown role cannot read district summaries",
            default_audit_scope="ALL",
            runner=_run,
        )

    def district_detail(self, actor: Actor, *, district_id: str) -> Dict[str, Any]:
        def _run(_effective: Optional[str]) -> Tuple[Dict[str, Any], int, str]:
            items, hit = self._cached_fetch(
                f"nidh:district:{district_id}",
                "district_detail",
                lambda: self._store.fetch_district_detail(district_id),
            )
            return {"district_id": district_id, "cache_hit": hit, "coverage": items}, len(items), district_id

        return self._execute(
            actor=actor,
            endpoint="district_detail",
            path=f"/v1/dashboard/districts/{district_id}",
            allowed_roles=_AGGREGATE_ROLES,
            requested_district=district_id,
            deny_detail="RBAC denied: unknown role cannot read district coverage",
            default_audit_scope=district_id,
            runner=_run,
        )

    def list_facilities(
        self, actor: Actor, *, district_id: Optional[str] = None, cursor: Optional[str] = None, limit: int = 25
    ) -> Dict[str, Any]:
        def _run(effective_district: Optional[str]) -> Tuple[Dict[str, Any], int, str]:
            items = self._store.fetch_facilities(district_id=effective_district, cursor=cursor, limit=limit)
            next_cursor = items[-1]["facility_id"] if len(items) == limit else None
            return (
                {
                    "district_scope": effective_district or "ALL",
                    "count": len(items),
                    "next_cursor": next_cursor,
                    "facilities": items,
                },
                len(items),
                effective_district or "NATIONAL",
            )

        return self._execute(
            actor=actor,
            endpoint="facilities",
            path="/v1/facilities",
            allowed_roles=_OPERATIONAL_ROLES,
            requested_district=district_id,
            deny_detail="PUBLIC_VIEWER may access aggregate dashboards only"
            if actor.role == ROLE_PUBLIC
            else "RBAC denied: role cannot inspect facilities",
            default_audit_scope="NATIONAL",
            runner=_run,
        )

    def recent_rejects(self, actor: Actor, *, limit: int = 20) -> Dict[str, Any]:
        def _run(_effective: Optional[str]) -> Tuple[Dict[str, Any], int, str]:
            counts, recent = self._store.fetch_rejects(limit)
            return {"counts_by_reason": counts, "recent": recent}, len(recent), "NATIONAL"

        return self._execute(
            actor=actor,
            endpoint="rejects",
            path="/v1/rejects",
            allowed_roles=_ANALYST_ONLY,
            requested_district=None,
            deny_detail="Only NATIONAL_ANALYST can inspect DLQ rejects",
            default_audit_scope="NATIONAL",
            runner=_run,
        )

    def cold_chain_alerts(self, actor: Actor, *, limit: int = 20) -> Dict[str, Any]:
        def _run(effective_district: Optional[str]) -> Tuple[Dict[str, Any], int, str]:
            alerts = self._store.fetch_cold_chain_alerts(district_id=effective_district, limit=limit)
            return {"alerts": alerts}, len(alerts), effective_district or "NATIONAL"

        return self._execute(
            actor=actor,
            endpoint="cold_chain_alerts",
            path="/v1/alerts/cold-chain",
            allowed_roles=_OPERATIONAL_ROLES,
            requested_district=None,
            deny_detail="PUBLIC_VIEWER may access aggregate dashboards only"
            if actor.role == ROLE_PUBLIC
            else "RBAC denied: role cannot inspect cold-chain alerts",
            default_audit_scope="NATIONAL",
            runner=_run,
        )

    def audit_logs(self, actor: Actor, *, limit: int = 25) -> Dict[str, Any]:
        def _run(_effective: Optional[str]) -> Tuple[Dict[str, Any], int, str]:
            logs = self._store.fetch_audit_logs(limit)
            return {"audit_logs": logs}, len(logs), "NATIONAL"

        return self._execute(
            actor=actor,
            endpoint="audit_logs",
            path="/v1/audit-logs",
            allowed_roles=_ANALYST_ONLY,
            requested_district=None,
            deny_detail="Only NATIONAL_ANALYST can inspect read audit logs",
            default_audit_scope="NATIONAL",
            runner=_run,
        )
