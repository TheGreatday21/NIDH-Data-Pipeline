"""FastAPI composition root for NIDH stateless ingestion (delegates to IngestDispatch)."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import os
import socket
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from ingest_dispatch import IngestDispatch
from nidh_contract import (
    DEFAULT_INGEST_API_KEY,
    DEFAULT_KAFKA_BOOTSTRAP,
    DEFAULT_SENSOR_TOPIC,
    DEFAULT_VACC_TOPIC,
)
from nidh_contract.cold_chain import UNKNOWN_DISTRICT
from nidh_contract.vaccination import CLOCK_SKEW_TOLERANCE_SEC, MAX_BATCH_SIZE
from publisher import KafkaStreamPublisher

INGEST_API_KEY = os.getenv("NIDH_INGEST_API_KEY", DEFAULT_INGEST_API_KEY)
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", DEFAULT_KAFKA_BOOTSTRAP)
VACC_TOPIC = os.getenv("KAFKA_VACC_TOPIC", DEFAULT_VACC_TOPIC)
SENSOR_TOPIC = os.getenv("KAFKA_SENSOR_TOPIC", DEFAULT_SENSOR_TOPIC)
SKEW_TOLERANCE = float(os.getenv("CLOCK_SKEW_TOLERANCE_SEC", str(CLOCK_SKEW_TOLERANCE_SEC)))
NODE_NAME = os.getenv("NODE_NAME", socket.gethostname())

INGEST_REQUESTS = Counter("nidh_ingest_requests_total", "Total HTTP ingestion requests", ["stream", "status"])
INGEST_RECORDS_ACKED = Counter("nidh_ingest_records_acked_total", "Total events acknowledged at Barrier #1", ["stream"])
INGEST_LATENCY = Histogram(
    "nidh_ingest_latency_seconds",
    "End-to-end ingestion acknowledgement latency (seconds)",
    ["stream"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)
CLOCK_SKEW_FLAGGED = Counter("nidh_clock_skew_flagged_total", "Batches flagged with tablet clock skew exceeding tolerance")


class _PrometheusMetrics:
    def inc_request(self, stream: str, status: str) -> None:
        INGEST_REQUESTS.labels(stream=stream, status=status).inc()

    def inc_acked(self, stream: str, count: int) -> None:
        INGEST_RECORDS_ACKED.labels(stream=stream).inc(count)

    def observe_latency(self, stream: str, seconds: float) -> None:
        INGEST_LATENCY.labels(stream=stream).observe(seconds)

    def inc_clock_skew(self) -> None:
        CLOCK_SKEW_FLAGGED.inc()


@asynccontextmanager
async def lifespan(application: FastAPI):
    vacc_publisher = KafkaStreamPublisher.from_config(
        {
            "bootstrap.servers": KAFKA_BOOTSTRAP,
            "acks": "all",
            "enable.idempotence": True,
            "retries": 10,
            "retry.backoff.ms": 100,
            "delivery.timeout.ms": 12000,
            "request.timeout.ms": 5000,
            "linger.ms": 5,
            "batch.num.messages": MAX_BATCH_SIZE,
            "compression.type": "lz4",
            "socket.keepalive.enable": True,
        },
        name="kafka-vacc-poller",
        flush_timeout_sec=5.0,
    )
    sensor_publisher = KafkaStreamPublisher.from_config(
        {
            "bootstrap.servers": KAFKA_BOOTSTRAP,
            "acks": "1",
            "retries": 3,
            "delivery.timeout.ms": 5000,
            "linger.ms": 10,
            "compression.type": "lz4",
        },
        name="kafka-sensor-poller",
        flush_timeout_sec=2.0,
    )
    application.state.dispatch = IngestDispatch(
        api_key=INGEST_API_KEY,
        node_name=NODE_NAME,
        vacc_publisher=vacc_publisher,
        sensor_publisher=sensor_publisher,
        vacc_topic=VACC_TOPIC,
        sensor_topic=SENSOR_TOPIC,
        max_batch_size=MAX_BATCH_SIZE,
        clock_skew_tolerance_sec=SKEW_TOLERANCE,
        metrics=_PrometheusMetrics(),
    )
    try:
        yield
    finally:
        vacc_publisher.close()
        sensor_publisher.close()


app = FastAPI(title="NIDH Stateless Ingestion API", version="1.0.0", lifespan=lifespan)


class BatchPayload(BaseModel):
    batch_no: str = Field(..., min_length=1, max_length=128)
    device_id: str = Field(..., min_length=1, max_length=128)
    facility_id: str = Field(..., min_length=1, max_length=32)
    district_id: str = Field(..., min_length=1, max_length=32)
    device_send_ts: str = Field(..., description="ISO 8601 device clock at exact moment of upload")
    records: List[Dict[str, Any]] = Field(..., min_length=1)


class SmsUssdPayload(BaseModel):
    sender_device: str
    facility_id: str
    district_id: str
    child_id: str
    vaccine_code: str
    dose_no: int
    administered_at: Optional[str] = None
    record_id: Optional[str] = None


class SensorReading(BaseModel):
    sensor_id: str
    facility_id: str
    district_id: Optional[str] = UNKNOWN_DISTRICT
    ts: str
    temp_c: float


class SensorBatchPayload(BaseModel):
    readings: List[SensorReading] = Field(..., min_length=1, max_length=MAX_BATCH_SIZE)


def _to_response(status: int, body: Dict[str, Any]) -> JSONResponse:
    if status >= 400:
        raise HTTPException(status_code=status, detail=body.get("detail"))
    return JSONResponse(status_code=status, content=body)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "node": NODE_NAME, "server_utc": datetime.now(timezone.utc).isoformat()}


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/batches")
def ingest_vaccination_batch(
    batch: BatchPayload, request: Request, x_api_key: Optional[str] = Header(default=None)
):
    status, body = request.app.state.dispatch.submit_vaccination_batch(
        api_key=x_api_key,
        batch_no=batch.batch_no,
        device_id=batch.device_id,
        facility_id=batch.facility_id,
        district_id=batch.district_id,
        device_send_ts=batch.device_send_ts,
        records=batch.records,
    )
    return _to_response(status, body)


@app.post("/v1/sms-ussd")
def ingest_sms_ussd(
    payload: SmsUssdPayload, request: Request, x_api_key: Optional[str] = Header(default=None)
):
    status, body = request.app.state.dispatch.submit_sms_ussd(
        api_key=x_api_key,
        sender_device=payload.sender_device,
        facility_id=payload.facility_id,
        district_id=payload.district_id,
        child_id=payload.child_id,
        vaccine_code=payload.vaccine_code,
        dose_no=payload.dose_no,
        administered_at=payload.administered_at,
        record_id=payload.record_id,
    )
    return _to_response(status, body)


@app.post("/v1/sensors")
def ingest_sensors(
    payload: SensorBatchPayload, request: Request, x_api_key: Optional[str] = Header(default=None)
):
    status, body = request.app.state.dispatch.submit_sensor_batch(
        api_key=x_api_key,
        readings=[r.model_dump() for r in payload.readings],
    )
    return _to_response(status, body)
