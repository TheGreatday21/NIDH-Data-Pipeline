"""FastAPI composition root for NIDH Coverage View reads (delegates to ReadGateway)."""

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
import jwt
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from psycopg_pool import ConnectionPool
from pydantic import BaseModel
import redis

from nidh_contract import DEFAULT_CRDB_DSN, DEFAULT_JWT_SECRET, DEFAULT_MOCK_USERS
from read_gateway import AccessDeniedError, Actor, QueuedAuditSink, ReadGateway

CRDB_DSN = os.getenv("CRDB_DSN", DEFAULT_CRDB_DSN)
VALKEY_HOST = os.getenv("VALKEY_HOST", "valkey")
VALKEY_PORT = int(os.getenv("VALKEY_PORT", "6379"))
CACHE_TTL = int(os.getenv("CACHE_TTL_SECONDS", "20"))
JWT_SECRET = os.getenv("NIDH_JWT_SECRET", DEFAULT_JWT_SECRET)
JWT_ALG = "HS256"
DASHBOARD_HTML = (Path(__file__).resolve().parent / "static" / "dashboard.html").read_text(encoding="utf-8")

READ_REQUESTS = Counter("nidh_read_requests_total", "Total Read API requests", ["endpoint", "role", "status"])
READ_LATENCY = Histogram(
    "nidh_read_latency_seconds",
    "Read API request latency (seconds)",
    ["endpoint"],
    buckets=(0.002, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0),
)
CACHE_HITS = Counter("nidh_cache_hits_total", "Valkey hot-key cache hits", ["key_prefix"])
CACHE_MISSES = Counter("nidh_cache_misses_total", "Valkey hot-key cache misses", ["key_prefix"])
AUDIT_WRITTEN = Counter("nidh_audit_reads_logged_total", "Read events recorded in audit_read_log")
AUDIT_DROPPED = Counter("nidh_read_audit_dropped_total", "Read audit entries dropped because queue was full")


class _PrometheusMetrics:
    def inc_request(self, endpoint: str, role: str, status: str) -> None:
        READ_REQUESTS.labels(endpoint=endpoint, role=role, status=status).inc()

    def observe_latency(self, endpoint: str, seconds: float) -> None:
        READ_LATENCY.labels(endpoint=endpoint).observe(seconds)

    def inc_cache_hit(self, key_prefix: str) -> None:
        CACHE_HITS.labels(key_prefix=key_prefix).inc()

    def inc_cache_miss(self, key_prefix: str) -> None:
        CACHE_MISSES.labels(key_prefix=key_prefix).inc()


class CockroachReadStore:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool

    def fetch_national_summary(self) -> Dict[str, Any]:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT vaccine_code, dose_no, total_doses, unique_children,
                           districts_reporting, active_cold_breaches, updated_at_server
                    FROM mv_national_summary
                    ORDER BY vaccine_code, dose_no
                    """
                )
                rows = cur.fetchall()
        items = [
            {
                "vaccine_code": r[0],
                "dose_no": int(r[1]),
                "total_doses": int(r[2]),
                "unique_children": int(r[3]),
                "districts_reporting": int(r[4]),
                "active_cold_breaches": int(r[5]),
                "updated_at": r[6].isoformat() if r[6] else None,
            }
            for r in rows
        ]
        return {
            "total_doses_all_vaccines": sum(i["total_doses"] for i in items),
            "active_cold_chain_breaches": items[0]["active_cold_breaches"] if items else 0,
            "by_vaccine_dose": items,
        }

    def fetch_districts(self, *, district_id: Optional[str], limit: int) -> List[Dict[str, Any]]:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                if district_id is not None:
                    cur.execute(
                        """
                        SELECT district_id, SUM(dose_count) AS doses, SUM(unique_children) AS children, MAX(updated_at_server)
                        FROM mv_district_daily_coverage
                        WHERE district_id = %s
                        GROUP BY district_id
                        """,
                        (district_id,),
                    )
                else:
                    cur.execute(
                        """
                        SELECT district_id, SUM(dose_count) AS doses, SUM(unique_children) AS children, MAX(updated_at_server)
                        FROM mv_district_daily_coverage
                        GROUP BY district_id
                        ORDER BY doses DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                rows = cur.fetchall()
        return [
            {
                "district_id": r[0],
                "total_doses": int(r[1]),
                "unique_children_sum": int(r[2]),
                "updated_at": r[3].isoformat() if r[3] else None,
            }
            for r in rows
        ]

    def fetch_district_detail(self, district_id: str) -> List[Dict[str, Any]]:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT vaccine_code, dose_no, dose_count, unique_children, updated_at_server
                    FROM mv_district_daily_coverage
                    WHERE district_id = %s
                    ORDER BY vaccine_code, dose_no
                    """,
                    (district_id,),
                )
                rows = cur.fetchall()
        return [
            {
                "vaccine_code": r[0],
                "dose_no": int(r[1]),
                "dose_count": int(r[2]),
                "unique_children": int(r[3]),
                "updated_at": r[4].isoformat() if r[4] else None,
            }
            for r in rows
        ]

    def fetch_facilities(
        self, *, district_id: Optional[str], cursor: Optional[str], limit: int
    ) -> List[Dict[str, Any]]:
        clauses: List[str] = []
        params: List[Any] = []
        if district_id:
            clauses.append("district_id = %s")
            params.append(district_id)
        if cursor:
            clauses.append("facility_id > %s")
            params.append(cursor)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)
        with self._pool.connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute("SET LOCAL statement_timeout = '3000ms'")
                    cur.execute(
                        f"""
                        SELECT facility_id, district_id, records_synced, last_sync_at
                        FROM mv_facility_activity
                        {where_sql}
                        ORDER BY facility_id ASC LIMIT %s
                        """,
                        tuple(params),
                    )
                    rows = cur.fetchall()
        return [
            {
                "facility_id": r[0],
                "district_id": r[1],
                "records_synced": int(r[2]),
                "last_sync_at": r[3].isoformat() if r[3] else None,
            }
            for r in rows
        ]

    def fetch_rejects(self, limit: int) -> Tuple[Dict[str, int], List[Dict[str, Any]]]:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT reject_id, batch_no, record_id, child_id, reason_code, detail, detected_at_server
                    FROM rejected_records
                    ORDER BY detected_at_server DESC LIMIT %s
                    """,
                    (limit,),
                )
                rows = cur.fetchall()
                cur.execute("SELECT reason_code, COUNT(*) FROM rejected_records GROUP BY reason_code ORDER BY COUNT(*) DESC")
                counts = {r[0]: int(r[1]) for r in cur.fetchall()}
        recent = [
            {
                "reject_id": str(r[0]),
                "batch_no": r[1],
                "record_id": r[2],
                "child_id": r[3],
                "reason_code": r[4],
                "detail": r[5],
                "detected_at": r[6].isoformat() if r[6] else None,
            }
            for r in rows
        ]
        return counts, recent

    def fetch_cold_chain_alerts(self, *, district_id: Optional[str], limit: int) -> List[Dict[str, Any]]:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                if district_id is not None:
                    cur.execute(
                        """
                        SELECT sensor_id, facility_id, district_id, extreme_temp_c, state, breach_start_server, mock_sms_ref
                        FROM cold_chain_alerts WHERE district_id = %s
                        ORDER BY breach_start_server DESC LIMIT %s
                        """,
                        (district_id, limit),
                    )
                else:
                    cur.execute(
                        """
                        SELECT sensor_id, facility_id, district_id, extreme_temp_c, state, breach_start_server, mock_sms_ref
                        FROM cold_chain_alerts
                        ORDER BY breach_start_server DESC LIMIT %s
                        """,
                        (limit,),
                    )
                rows = cur.fetchall()
        return [
            {
                "sensor_id": r[0],
                "facility_id": r[1],
                "district_id": r[2],
                "extreme_temp_c": round(float(r[3]), 2),
                "state": r[4],
                "started_at": r[5].isoformat() if r[5] else None,
                "mock_sms_ref": r[6],
            }
            for r in rows
        ]

    def fetch_audit_logs(self, limit: int) -> List[Dict[str, Any]]:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT actor_id, role, district_scope, endpoint, rows_returned, accessed_at_server
                    FROM audit_read_log
                    ORDER BY accessed_at_server DESC LIMIT %s
                    """,
                    (limit,),
                )
                rows = cur.fetchall()
        return [
            {
                "actor_id": r[0],
                "role": r[1],
                "district_scope": r[2],
                "endpoint": r[3],
                "rows_returned": int(r[4]),
                "accessed_at": r[5].isoformat() if r[5] else None,
            }
            for r in rows
        ]

    def write_audit_batch(self, batch: List[Tuple[Any, ...]]) -> None:
        with self._pool.connection() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO audit_read_log (actor_id, role, district_scope, endpoint, rows_returned)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    batch,
                )
            conn.commit()


@asynccontextmanager
async def lifespan(application: FastAPI):
    pool = ConnectionPool(conninfo=CRDB_DSN, min_size=2, max_size=20, timeout=5.0, open=True)
    store = CockroachReadStore(pool)
    cache = redis.Redis(host=VALKEY_HOST, port=VALKEY_PORT, decode_responses=True, socket_timeout=1.5)
    audit = QueuedAuditSink(
        store.write_audit_batch,
        on_written=AUDIT_WRITTEN.inc,
        on_dropped=AUDIT_DROPPED.inc,
        on_error=lambda exc: print(f"[read-api] Transient audit write error: {exc}", flush=True),
    )
    application.state.gateway = ReadGateway(
        store=store,
        cache=cache,
        audit=audit,
        cache_ttl_sec=CACHE_TTL,
        metrics=_PrometheusMetrics(),
    )
    try:
        yield
    finally:
        audit.close()
        pool.close()


app = FastAPI(title="NIDH Isolated Read API & Minimal Dashboard", version="1.0.0", lifespan=lifespan)


class TokenRequest(BaseModel):
    username: str
    password: str


def _get_actor(authorization: Optional[str] = Header(default=None)) -> Actor:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer JWT token (obtain via POST /v1/auth/token)")
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
        return Actor(actor_id=str(claims["sub"]), role=str(claims["role"]), district_id=claims.get("district_id"))
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail=f"Invalid JWT token: {exc}")


def _call_gateway(fn: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
    try:
        return fn()
    except AccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=exc.detail)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": "read-api", "server_utc": datetime.now(timezone.utc).isoformat()}


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/auth/token")
def issue_token(req: TokenRequest):
    user = DEFAULT_MOCK_USERS.get(req.username)
    if user is None or user["password"] != req.password:
        raise HTTPException(status_code=401, detail="Invalid mock credentials")
    now = datetime.now(timezone.utc)
    payload = {
        "sub": req.username,
        "role": user["role"],
        "district_id": user["district_id"],
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=12)).timestamp()),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)
    return {"access_token": token, "token_type": "bearer", "role": user["role"], "district_id": user["district_id"]}


@app.get("/v1/dashboard/national")
def national_summary(request: Request, actor: Actor = Depends(_get_actor)):
    return _call_gateway(lambda: request.app.state.gateway.national_summary(actor))


@app.get("/v1/dashboard/districts")
def list_districts(request: Request, limit: int = Query(default=25, ge=1, le=150), actor: Actor = Depends(_get_actor)):
    return _call_gateway(lambda: request.app.state.gateway.list_districts(actor, limit=limit))


@app.get("/v1/dashboard/districts/{district_id}")
def district_detail(district_id: str, request: Request, actor: Actor = Depends(_get_actor)):
    return _call_gateway(lambda: request.app.state.gateway.district_detail(actor, district_id=district_id))


@app.get("/v1/facilities")
def list_facilities(
    request: Request,
    district_id: Optional[str] = Query(default=None),
    cursor: Optional[str] = Query(default=None, description="Last facility_id for cursor pagination"),
    limit: int = Query(default=25, ge=1, le=100),
    actor: Actor = Depends(_get_actor),
):
    return _call_gateway(
        lambda: request.app.state.gateway.list_facilities(actor, district_id=district_id, cursor=cursor, limit=limit)
    )


@app.get("/v1/rejects")
def recent_rejects(request: Request, limit: int = Query(default=20, ge=1, le=100), actor: Actor = Depends(_get_actor)):
    return _call_gateway(lambda: request.app.state.gateway.recent_rejects(actor, limit=limit))


@app.get("/v1/alerts/cold-chain")
def cold_chain_alerts(request: Request, limit: int = Query(default=20, ge=1, le=100), actor: Actor = Depends(_get_actor)):
    return _call_gateway(lambda: request.app.state.gateway.cold_chain_alerts(actor, limit=limit))


@app.get("/v1/audit-logs")
def audit_logs(request: Request, limit: int = Query(default=25, ge=1, le=100), actor: Actor = Depends(_get_actor)):
    return _call_gateway(lambda: request.app.state.gateway.audit_logs(actor, limit=limit))


@app.get("/", response_class=HTMLResponse)
def minimal_dashboard():
    return DASHBOARD_HTML
