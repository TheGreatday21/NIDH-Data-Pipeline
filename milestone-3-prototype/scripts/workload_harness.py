#!/usr/bin/env python3
"""Unified synthetic workload harness for M3 smoke checks and M4 experiments (stdlib only)."""

import argparse
import concurrent.futures
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import random
import ssl
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import urllib.error
import urllib.request
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nidh_contract import DEFAULT_INGEST_API_KEY
from nidh_contract.vaccination import VALID_VACCINES

VACCINES = list(VALID_VACCINES)
DISTRICTS_NON_HOT = [f"D{i:03d}" for i in range(2, 151)]

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

HttpTransport = Callable[
    [str, str, Optional[Dict[str, Any]], Optional[Dict[str, str]], float],
    Tuple[int, Dict[str, Any], float],
]


@dataclass(frozen=True)
class RateSegment:
    name: str
    duration_sec: float
    start_rate: float
    end_rate: float


def target_rate_at(segment: RateSegment, elapsed_sec: float) -> float:
    if segment.duration_sec <= 0:
        return segment.end_rate
    frac = min(1.0, max(0.0, elapsed_sec / segment.duration_sec))
    return segment.start_rate + (segment.end_rate - segment.start_rate) * frac


def iso_now(offset_sec: float = 0.0) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=offset_sec)).isoformat()


def pick_district(rng: random.Random) -> str:
    return "D001" if rng.random() < 0.20 else rng.choice(DISTRICTS_NON_HOT)


def pct(vals: Sequence[float], p: float) -> float:
    if not vals:
        return 0.0
    ordered = sorted(vals)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


def build_vacc_record(
    rng: random.Random,
    child_num: int,
    facility_id: str,
    district_id: str,
    batch_no: str,
    device_id: str,
    vaccine_code: Optional[str] = None,
    dose_no: Optional[int] = None,
    device_ts_offset_sec: float = 0.0,
    child_profile: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    ts = iso_now(device_ts_offset_sec)
    rec: Dict[str, Any] = {
        "record_id": str(uuid.uuid4()),
        "child_id": f"SYN-{child_num:010d}",
        "facility_id": facility_id,
        "district_id": district_id,
        "vaccine_code": vaccine_code or rng.choice(VACCINES),
        "dose_no": dose_no if dose_no is not None else rng.randint(1, 3),
        "batch_no": batch_no,
        "device_id": device_id,
        "administered_at": ts,
        "device_ts": ts,
        "payload_padding": "P" * 620,
    }
    if child_profile is not None:
        rec["child_profile"] = child_profile
    return rec


def http_json(
    url: str,
    method: str = "GET",
    payload: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 15.0,
) -> Tuple[int, Dict[str, Any], float]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return resp.status, body, (time.perf_counter() - t0) * 1000.0
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"error": raw}
        return err.code, body, (time.perf_counter() - t0) * 1000.0
    except Exception as exc:
        return 0, {"error": str(exc)}, (time.perf_counter() - t0) * 1000.0


class AnnexCLogger:
    def __init__(self, out_dir: Path) -> None:
        out_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._sent_f = open(out_dir / "sent.jsonl", "a", encoding="utf-8")
        self._ack_f = open(out_dir / "ack.jsonl", "a", encoding="utf-8")

    def log_sent(self, batch_no: str, records: Sequence[Dict[str, Any]], expect_valid: bool = True) -> None:
        ts = iso_now()
        lines = [
            json.dumps(
                {
                    "ts": ts,
                    "batch_no": batch_no,
                    "record_id": r.get("record_id"),
                    "child_id": r.get("child_id"),
                    "vaccine_code": r.get("vaccine_code"),
                    "dose_no": r.get("dose_no"),
                    "expect_valid": expect_valid,
                }
            )
            + "\n"
            for r in records
        ]
        with self._lock:
            self._sent_f.writelines(lines)
            self._sent_f.flush()

    def log_ack(
        self, batch_no: str, record_ids: Sequence[str], latency_ms: float, handled_by: str, expect_valid: bool = True
    ) -> None:
        ts = iso_now()
        lat = round(latency_ms, 2)
        lines = [
            json.dumps(
                {
                    "ts": ts,
                    "batch_no": batch_no,
                    "record_id": rid,
                    "latency_ms": lat,
                    "handled_by": handled_by,
                    "expect_valid": expect_valid,
                }
            )
            + "\n"
            for rid in record_ids
        ]
        with self._lock:
            self._ack_f.writelines(lines)
            self._ack_f.flush()

    def close(self) -> None:
        self._sent_f.close()
        self._ack_f.close()


def send_batch(
    base_url: str,
    api_key: str,
    batch_payload: Dict[str, Any],
    logger: AnnexCLogger,
    max_retries: int = 4,
    expect_valid: bool = True,
    transport: HttpTransport = http_json,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Tuple[int, Dict[str, Any], float, int]:
    """Send one Vaccination Batch with bounded jittered retries and Annex C logging."""
    logger.log_sent(batch_payload["batch_no"], batch_payload["records"], expect_valid=expect_valid)
    status, body, lat_ms = 0, {}, 0.0
    retries = 0
    for attempt in range(max_retries + 1):
        status, body, lat_ms = transport(
            f"{base_url}/v1/batches", "POST", batch_payload, {"X-API-Key": api_key}, 15.0
        )
        if status == 202:
            logger.log_ack(
                batch_payload["batch_no"],
                body.get("acked_record_ids", []),
                lat_ms,
                body.get("handled_by", "unknown"),
                expect_valid=expect_valid,
            )
            return status, body, lat_ms, retries
        if status in (400, 401, 413):
            return status, body, lat_ms, retries
        if attempt < max_retries:
            retries += 1
            cap = min(0.25 * (2**attempt), 3.0)
            sleep_fn(random.uniform(0.05, cap))
    return status, body, lat_ms, retries


def run_paced_schedule(
    segments: Sequence[RateSegment],
    *,
    base_url: str,
    api_key: str,
    batch_size: int,
    max_fac: int,
    max_dev: int,
    child_start: int,
    batch_prefix_fn: Callable[[str], str],
    max_retries: int,
    max_workers: int,
    logger: AnnexCLogger,
    timeseries_path: Path,
    transport: HttpTransport = http_json,
    report_interval_sec: float = 10.0,
    on_phase_done: Optional[Callable[[Dict[str, Any]], None]] = None,
    on_window: Optional[Callable[[str, float, float, float, int, int], None]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Run piecewise-linear monotonic batch schedules and emit windowed timeseries CSV rows."""
    phase_summaries: List[Dict[str, Any]] = []
    all_lats: List[float] = []
    totals = {"ok_rec": 0, "ok_b": 0, "err": 0, "shed": 0, "retries": 0, "d001_rec": 0}
    child_cursor = child_start
    batch_idx = 0
    t_global = time.monotonic()

    with open(timeseries_path, "w", encoding="utf-8") as ts_f:
        ts_f.write("elapsed_sec,phase,target_rec_s,achieved_rec_s,p50_ms,p95_ms,p99_ms,err_batches,shed_429\n")
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            for seg in segments:
                if seg.duration_sec <= 0:
                    continue
                lock = threading.Lock()
                pl_lats: List[float] = []
                w_lats: List[float] = []
                counts = {
                    "ok_rec": 0,
                    "ok_b": 0,
                    "err": 0,
                    "shed": 0,
                    "retries": 0,
                    "d001_rec": 0,
                    "w_ok": 0,
                    "w_err": 0,
                    "w_shed": 0,
                }
                prefix = batch_prefix_fn(seg.name)

                def dispatch(idx: int, c0: int, b_prefix: str = prefix) -> None:
                    lrng = random.Random(idx * 31 + child_start)
                    fac_id = f"F{lrng.randint(1, max_fac):04d}"
                    dev_id = f"DEV-{lrng.randint(1, max_dev):04d}"
                    bno = f"{b_prefix}-{idx:06d}"
                    recs: List[Dict[str, Any]] = []
                    d001_cnt = 0
                    for i in range(batch_size):
                        dist = pick_district(lrng)
                        if dist == "D001":
                            d001_cnt += 1
                        cnum = ((c0 + i - 1) % 999999) + 1
                        recs.append(
                            build_vacc_record(
                                lrng, cnum, fac_id, dist, bno, dev_id, VACCINES[(idx + i) % len(VACCINES)], ((idx + i) % 3) + 1
                            )
                        )
                    batch_body = {
                        "batch_no": bno,
                        "device_id": dev_id,
                        "facility_id": fac_id,
                        "district_id": recs[0]["district_id"],
                        "device_send_ts": iso_now(),
                        "records": recs,
                    }
                    st, _, lat_ms, retries = send_batch(
                        base_url, api_key, batch_body, logger, max_retries=max_retries, transport=transport
                    )
                    with lock:
                        pl_lats.append(lat_ms)
                        w_lats.append(lat_ms)
                        counts["retries"] += retries
                        if st == 202:
                            counts["ok_b"] += 1
                            counts["ok_rec"] += len(recs)
                            counts["w_ok"] += len(recs)
                            counts["d001_rec"] += d001_cnt
                        elif st == 429:
                            counts["shed"] += 1
                            counts["w_shed"] += 1
                        else:
                            counts["err"] += 1
                            counts["w_err"] += 1

                t_phase = time.monotonic()
                next_send = t_phase
                last_rep = t_phase
                futures = []
                while True:
                    now = time.monotonic()
                    p_elapsed = now - t_phase
                    if p_elapsed >= seg.duration_sec:
                        break
                    cur_rate = target_rate_at(seg, p_elapsed)

                    if now - last_rep >= report_interval_sec:
                        wdur = now - last_rep
                        with lock:
                            wl = list(w_lats)
                            w_lats.clear()
                            wok, werr, wshed = counts["w_ok"], counts["w_err"], counts["w_shed"]
                            counts["w_ok"] = counts["w_err"] = counts["w_shed"] = 0
                        achieved_now = wok / max(wdur, 0.1)
                        p50, p95, p99 = pct(wl, 50), pct(wl, 95), pct(wl, 99)
                        g_elapsed = now - t_global
                        ts_f.write(
                            f"{g_elapsed:.1f},{seg.name},{cur_rate:.1f},{achieved_now:.2f},{p50},{p95},{p99},{werr},{wshed}\n"
                        )
                        ts_f.flush()
                        if on_window is not None:
                            on_window(seg.name, g_elapsed, achieved_now, p95, werr, wshed)
                        last_rep = now

                    if now < next_send:
                        time.sleep(min(0.02, next_send - now))
                        continue
                    batch_idx += 1
                    c0 = child_cursor
                    child_cursor = ((child_cursor + batch_size - 1) % 999000) + 1
                    futures.append(pool.submit(dispatch, batch_idx, c0))
                    next_send += batch_size / max(cur_rate, 0.1)

                concurrent.futures.wait(futures)
                actual_dur = time.monotonic() - t_phase
                p_summary = {
                    "phase": seg.name,
                    "duration_sec": round(actual_dur, 1),
                    "target_end_rec_s": round(seg.end_rate, 1),
                    "records_acked": counts["ok_rec"],
                    "achieved_rec_s": round(counts["ok_rec"] / max(actual_dur, 0.1), 2),
                    "p50_ms": pct(pl_lats, 50),
                    "p95_ms": pct(pl_lats, 95),
                    "p99_ms": pct(pl_lats, 99),
                    "shed_429": counts["shed"],
                    "errors": counts["err"],
                }
                phase_summaries.append(p_summary)
                all_lats.extend(pl_lats)
                for key in totals:
                    totals[key] += counts[key]
                if on_phase_done is not None:
                    on_phase_done(p_summary)

    totals["duration_sec"] = time.monotonic() - t_global
    totals["latencies"] = all_lats
    return phase_summaries, totals


def run_smoke(args: argparse.Namespace, transport: HttpTransport = http_json) -> None:
    rng = random.Random(42)
    out_dir = Path(args.out_dir)
    logger = AnnexCLogger(out_dir)
    base_child = args.child_start if args.child_start > 1 else random.randint(900_000_000, 999_000_000)

    print("=== [SMOKE] Milestone 3 End-to-End Gate Verification ===")
    records = [
        build_vacc_record(
            rng,
            child_num=base_child + i,
            facility_id=f"F{rng.randint(1, 320):04d}",
            district_id=pick_district(rng),
            batch_no="SMOKE-BATCH-001",
            device_id="DEV-0001",
            vaccine_code=VACCINES[i % len(VACCINES)],
            dose_no=(i % 3) + 1,
        )
        for i in range(100)
    ]
    batch1 = {
        "batch_no": "SMOKE-BATCH-001",
        "device_id": "DEV-0001",
        "facility_id": "F0001",
        "district_id": "D001",
        "device_send_ts": iso_now(),
        "records": records,
    }
    st, body, lat, _ = send_batch(args.base_url, args.api_key, batch1, logger, expect_valid=True, transport=transport)
    print(f"1. Valid 100-event batch -> HTTP {st} ({lat:.1f} ms), handled_by={body.get('handled_by')}")

    st2, _, lat2, _ = send_batch(args.base_url, args.api_key, batch1, logger, expect_valid=True, transport=transport)
    print(f"2. Idempotent batch replay -> HTTP {st2} ({lat2:.1f} ms)")

    dup_rec = dict(records[0], record_id=str(uuid.uuid4()))
    dup_batch = {
        "batch_no": "SMOKE-LOGICAL-DUP",
        "device_id": "DEV-0002",
        "facility_id": "F0002",
        "district_id": dup_rec["district_id"],
        "device_send_ts": iso_now(),
        "records": [dup_rec],
    }
    st3, _, _, _ = send_batch(args.base_url, args.api_key, dup_batch, logger, expect_valid=False, transport=transport)
    print(f"3. Logical Duplicate Dose -> HTTP {st3} (routed to Reject Store)")

    poison_batch = {
        "batch_no": "SMOKE-POISON-001",
        "device_id": "DEV-0003",
        "facility_id": "F0003",
        "district_id": "D003",
        "device_send_ts": iso_now(),
        "records": [
            {
                "record_id": str(uuid.uuid4()),
                "child_id": "REAL-INVALID-999",
                "facility_id": "F0003",
                "district_id": "D003",
                "vaccine_code": "BCG",
                "dose_no": 1,
                "device_ts": iso_now(),
            }
        ],
    }
    st4, _, _, _ = send_batch(args.base_url, args.api_key, poison_batch, logger, expect_valid=False, transport=transport)
    print(f"4. Invalid non-SYN Child ID -> HTTP {st4} (routed to Reject Store SCHEMA_INVALID)")

    skew_rec = build_vacc_record(
        rng,
        child_num=base_child + 500,
        facility_id="F0010",
        district_id="D001",
        batch_no="SMOKE-SKEW-001",
        device_id="DEV-SKEW",
        vaccine_code="BCG",
        dose_no=1,
        device_ts_offset_sec=-(4 * 86400) + (3 * 3600),
    )
    skew_batch = {
        "batch_no": "SMOKE-SKEW-001",
        "device_id": "DEV-SKEW",
        "facility_id": "F0010",
        "district_id": "D001",
        "device_send_ts": iso_now(offset_sec=3 * 3600),
        "records": [skew_rec],
    }
    st5, body5, _, _ = send_batch(args.base_url, args.api_key, skew_batch, logger, expect_valid=True, transport=transport)
    print(f"5. Drifted tablet clock (+3h) -> HTTP {st5}, skew_warning={body5.get('clock_skew_warning')}")

    conflict_child = base_child + 600
    r_a = build_vacc_record(
        rng, conflict_child, "F0011", "D001", "SMOKE-MERGE-A", "DEV-A", "OPV", 1,
        child_profile={"caregiver_contact_token": "SYN-PHONE-7777", "home_facility_id": "F0011"},
    )
    r_b = build_vacc_record(
        rng, conflict_child, "F0012", "D001", "SMOKE-MERGE-B", "DEV-B", "OPV", 2,
        child_profile={"home_facility_id": "F0012", "birth_year_month": "2025-02"},
    )
    send_batch(
        args.base_url, args.api_key,
        {"batch_no": "SMOKE-MERGE-A", "device_id": "DEV-A", "facility_id": "F0011", "district_id": "D001", "device_send_ts": iso_now(), "records": [r_a]},
        logger, expect_valid=True, transport=transport,
    )
    time.sleep(0.2)
    send_batch(
        args.base_url, args.api_key,
        {"batch_no": "SMOKE-MERGE-B", "device_id": "DEV-B", "facility_id": "F0012", "district_id": "D001", "device_send_ts": iso_now(), "records": [r_b]},
        logger, expect_valid=True, transport=transport,
    )
    print(f"6. Profile Conflict edits on SYN-{conflict_child:010d} dispatched")

    sms_rid = str(uuid.uuid4())
    sms_cid = f"SYN-{base_child + 700:010d}"
    st7, _, _ = transport(
        f"{args.base_url}/v1/sms-ussd",
        "POST",
        {
            "sender_device": "USSD-RURAL-01",
            "facility_id": "F0099",
            "district_id": "D010",
            "child_id": sms_cid,
            "vaccine_code": "MCV",
            "dose_no": 1,
            "record_id": sms_rid,
        },
        {"X-API-Key": args.api_key},
        15.0,
    )
    logger.log_sent("SMS-SMOKE", [{"record_id": sms_rid, "child_id": sms_cid, "vaccine_code": "MCV", "dose_no": 1}], True)
    if st7 == 202:
        logger.log_ack("SMS-SMOKE", [sms_rid], 0.0, "sms-ussd", True)
    print(f"7. Rural SMS/USSD upload -> HTTP {st7}")

    sensor_readings = [
        {"sensor_id": f"SENS-{i:04d}", "facility_id": f"F{i:04d}", "district_id": "D001", "ts": iso_now(), "temp_c": round(rng.uniform(3.0, 6.5), 2)}
        for i in range(1, 16)
    ]
    sensor_readings.append(
        {"sensor_id": "SENS-0001", "facility_id": "F0001", "district_id": "D001", "ts": iso_now(), "temp_c": 11.4}
    )
    st8, _, _ = transport(
        f"{args.base_url}/v1/sensors", "POST", {"readings": sensor_readings}, {"X-API-Key": args.api_key}, 15.0
    )
    print(f"8. Cold-Chain Readings (15 normal + 1 breach 11.4 C) -> HTTP {st8}")
    logger.close()
    print(f"=== Smoke complete! Annex C logs saved to {out_dir}/sent.jsonl & ack.jsonl ===")


def run_e1(args: argparse.Namespace, transport: HttpTransport = http_json) -> None:
    k = args.k
    vacc_rate = 611.0 / k
    sensor_rate = 53.0 / k
    out_dir = Path(args.out_dir)
    logger = AnnexCLogger(out_dir)
    max_fac = max(1, 3200 // k)
    max_dev = max(1, 2240 // k)
    print(
        f"=== [E1] k={k} | vacc={vacc_rate:.1f}/s (batch={args.batch_size}) | sensor={sensor_rate:.1f}/s | dur={args.duration}s ===",
        flush=True,
    )

    stop_ev = threading.Event()
    s_lock = threading.Lock()
    s_stats = {"ok": 0, "err": 0}

    def sensor_loop() -> None:
        rng = random.Random(101 + args.child_start)
        per_tick = max(1, int(round(sensor_rate)))
        while not stop_ev.is_set():
            t0 = time.monotonic()
            readings = [
                {
                    "sensor_id": f"SENS-{fid:04d}",
                    "facility_id": f"F{fid:04d}",
                    "district_id": "D001" if fid <= max_fac // 5 else f"D{(fid % 149) + 2:03d}",
                    "ts": iso_now(),
                    "temp_c": 10.8 if rng.random() < 0.005 else round(rng.uniform(2.5, 7.5), 2),
                }
                for fid in (rng.randint(1, max_fac) for _ in range(per_tick))
            ]
            st, _, _ = transport(
                f"{args.base_url}/v1/sensors", "POST", {"readings": readings}, {"X-API-Key": args.api_key}, 15.0
            )
            with s_lock:
                if st == 202:
                    s_stats["ok"] += len(readings)
                else:
                    s_stats["err"] += 1
            time.sleep(max(0.0, 1.0 - (time.monotonic() - t0)))

    sensor_thread = threading.Thread(target=sensor_loop, daemon=True)
    sensor_thread.start()
    try:
        _, totals = run_paced_schedule(
            [RateSegment("steady", args.duration, vacc_rate, vacc_rate)],
            base_url=args.base_url,
            api_key=args.api_key,
            batch_size=args.batch_size,
            max_fac=max_fac,
            max_dev=max_dev,
            child_start=args.child_start,
            batch_prefix_fn=lambda _name: args.run_label,
            max_retries=args.max_retries,
            max_workers=args.max_workers,
            logger=logger,
            timeseries_path=out_dir / "timeseries.csv",
            transport=transport,
            on_window=lambda _p, el, rate, p95, err, shed: (
                print(
                    f"  [{args.run_label} {el:5.0f}s/{args.duration}s] rate={rate:5.1f}/s | p95={p95:6.1f} ms | err={err} | 429={shed}",
                    flush=True,
                )
                if int(el) % 60 < 10
                else None
            ),
        )
    finally:
        stop_ev.set()
        sensor_thread.join(timeout=2.0)
        logger.close()

    dur = totals["duration_sec"]
    lats = totals["latencies"]
    total_batches = totals["ok_b"] + totals["err"] + totals["shed"]
    summary = {
        "mode": "e1",
        "run_label": args.run_label,
        "k": k,
        "target_vacc_rec_s": round(vacc_rate, 2),
        "target_sensor_rec_s": round(sensor_rate, 2),
        "duration_sec": round(dur, 2),
        "vacc_records_acked": totals["ok_rec"],
        "d001_share_pct": round(100.0 * totals["d001_rec"] / max(totals["ok_rec"], 1), 2),
        "vacc_throughput_rec_s": round(totals["ok_rec"] / max(dur, 0.1), 2),
        "vacc_batches_ok": totals["ok_b"],
        "vacc_batches_err": totals["err"],
        "vacc_batches_429": totals["shed"],
        "vacc_total_retries": totals["retries"],
        "error_rate_pct": round(100.0 * (totals["err"] + totals["shed"]) / max(total_batches, 1), 3),
        "latency_ms": {"p50": pct(lats, 50), "p95": pct(lats, 95), "p99": pct(lats, 99), "max": round(max(lats), 2) if lats else 0.0},
        "sensor_readings_acked": s_stats["ok"],
        "sensor_errors": s_stats["err"],
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


def run_e2(args: argparse.Namespace, transport: HttpTransport = http_json) -> None:
    k = args.k
    plateau = 815.0 / k
    scale_t = args.time_scale
    out_dir = Path(args.out_dir)
    logger = AnnexCLogger(out_dir)
    segments = [
        RateSegment("ramp_up", int(300 * scale_t), plateau * 0.15, plateau),
        RateSegment("plateau_1x", int(900 * scale_t), plateau, plateau),
        RateSegment("ramp_down", int(600 * scale_t), plateau, plateau * 0.15),
        RateSegment("step_2x", int(300 * scale_t), plateau * 2.0, plateau * 2.0),
        RateSegment("step_3x", int(300 * scale_t), plateau * 3.0, plateau * 3.0),
    ]
    print(f"=== [E2] k={k} | plateau={plateau:.1f}/s | 2x={plateau*2:.1f}/s | 3x={plateau*3:.1f}/s ===", flush=True)
    try:
        phases, _ = run_paced_schedule(
            segments,
            base_url=args.base_url,
            api_key=args.api_key,
            batch_size=args.batch_size,
            max_fac=max(1, 3200 // k),
            max_dev=max(1, 2240 // k),
            child_start=args.child_start,
            batch_prefix_fn=lambda name: f"E2-{name}",
            max_retries=min(args.max_retries, 2),
            max_workers=max(args.max_workers, 32),
            logger=logger,
            timeseries_path=out_dir / "timeseries.csv",
            transport=transport,
            on_phase_done=lambda p: print(
                f"  [E2 {p['phase']:10s}] target={p['target_end_rec_s']:5.1f} | achieved={p['achieved_rec_s']:6.1f}/s | p95={p['p95_ms']:6.1f} ms | 429={p['shed_429']} | err={p['errors']}",
                flush=True,
            ),
        )
    finally:
        logger.close()

    burst_total = sum(p["records_acked"] for p in phases if p["phase"] in ("ramp_up", "plateau_1x", "ramp_down"))
    out = {
        "mode": "e2",
        "k": k,
        "burst_30min_total_records": burst_total,
        "grand_total_records": sum(p["records_acked"] for p in phases),
        "phases": phases,
    }
    (out_dir / "summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2), flush=True)


def run_const(args: argparse.Namespace, transport: HttpTransport = http_json) -> None:
    out_dir = Path(args.out_dir)
    logger = AnnexCLogger(out_dir)
    try:
        _, totals = run_paced_schedule(
            [RateSegment(args.phase_name, args.duration, args.rate, args.rate)],
            base_url=args.base_url,
            api_key=args.api_key,
            batch_size=args.batch_size,
            max_fac=max(1, 3200 // args.k),
            max_dev=max(1, 2240 // args.k),
            child_start=args.child_start,
            batch_prefix_fn=lambda _name: args.run_label,
            max_retries=args.max_retries,
            max_workers=args.max_workers,
            logger=logger,
            timeseries_path=out_dir / "timeseries.csv",
            transport=transport,
        )
    finally:
        logger.close()

    dur = totals["duration_sec"]
    lats = totals["latencies"]
    summary = {
        "mode": args.phase_name,
        "target_rec_s": args.rate,
        "duration_sec": round(dur, 2),
        "records_acked": totals["ok_rec"],
        "achieved_rec_s": round(totals["ok_rec"] / max(dur, 0.1), 2),
        "p50_ms": pct(lats, 50),
        "p95_ms": pct(lats, 95),
        "p99_ms": pct(lats, 99),
        "shed_429": totals["shed"],
        "errors": totals["err"],
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


def run_e3(args: argparse.Namespace, transport: HttpTransport = http_json) -> None:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    st, tok, _ = transport(
        f"{args.base_url}/v1/auth/token",
        "POST",
        {"username": "analyst_national", "password": "mock-analyst-pass"},
        None,
        15.0,
    )
    if st != 200:
        raise RuntimeError(f"Auth failed: {st} {tok}")
    auth_hdr = {"Authorization": f"Bearer {tok['access_token']}"}
    stop = threading.Event()
    s_lats: List[float] = []
    f_lats: List[float] = []
    stats = {"ok": 0, "err": 0, "hits": 0, "cache_total": 0}
    lock = threading.Lock()

    def worker(wid: int) -> None:
        rng = random.Random(wid + 4242)
        while not stop.is_set():
            is_sum = rng.random() < 0.70
            if is_sum:
                path = "/v1/dashboard/national" if rng.random() < 0.5 else f"/v1/dashboard/districts/D{rng.choice([1,1,1,2,3,4,5]):03d}"
            else:
                path = f"/v1/facilities?district_id=D{rng.randint(1, 20):03d}&limit=25"
            code, body, lat = transport(f"{args.base_url}{path}", "GET", None, auth_hdr, 10.0)
            with lock:
                if code != 200:
                    stats["err"] += 1
                elif not is_sum:
                    stats["ok"] += 1
                    f_lats.append(lat)
                else:
                    stats["ok"] += 1
                    s_lats.append(lat)
                    stats["cache_total"] += 1
                    if body.get("cache_hit"):
                        stats["hits"] += 1
            time.sleep(rng.uniform(0.4, 1.2))

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(args.vus)]
    t0 = time.monotonic()
    for t in threads:
        t.start()
    time.sleep(args.duration)
    stop.set()
    for t in threads:
        t.join(timeout=3.0)
    elapsed = time.monotonic() - t0
    all_l = s_lats + f_lats
    res = {
        "mode": "e3",
        "vus": args.vus,
        "duration_sec": round(elapsed, 2),
        "total_requests_ok": stats["ok"],
        "total_errors": stats["err"],
        "error_rate_pct": round(100.0 * stats["err"] / max(stats["ok"] + stats["err"], 1), 3),
        "throughput_req_s": round(stats["ok"] / max(elapsed, 0.1), 2),
        "cache_hit_rate_pct": round(100.0 * stats["hits"] / max(stats["cache_total"], 1), 2),
        "overall_latency_ms": {"p50": pct(all_l, 50), "p95": pct(all_l, 95), "p99": pct(all_l, 99)},
        "hot_summary_p95_ms": pct(s_lats, 95),
        "facility_query_p95_ms": pct(f_lats, 95),
    }
    (out_dir / "e3_summary.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2), flush=True)


def run_e6(args: argparse.Namespace, transport: HttpTransport = http_json) -> None:
    rng = random.Random(2026)
    out_dir = Path(args.out_dir)
    logger = AnnexCLogger(out_dir)
    base_child = args.child_start
    sent_batches = []
    for b in range(100):
        bno = f"E6-NORM-{b:04d}"
        recs = [
            build_vacc_record(rng, base_child + b * 20 + i, f"F{(b % 320)+1:04d}", pick_district(rng), bno, "DEV-E6", VACCINES[i % len(VACCINES)], (i % 3) + 1)
            for i in range(20)
        ]
        body = {"batch_no": bno, "device_id": "DEV-E6", "facility_id": recs[0]["facility_id"], "district_id": recs[0]["district_id"], "device_send_ts": iso_now(), "records": recs}
        send_batch(args.base_url, args.api_key, body, logger, expect_valid=True, transport=transport)
        sent_batches.append(body)

    for b in sent_batches[:3]:
        send_batch(args.base_url, args.api_key, b, logger, expect_valid=True, transport=transport)

    bno500 = f"E6-REPLAY500-{int(time.time())}"
    recs500 = [
        build_vacc_record(rng, base_child + 5000 + i, "F0001", "D001", bno500, "DEV-500", VACCINES[i % len(VACCINES)], (i % 3) + 1)
        for i in range(500)
    ]
    batch500 = {"batch_no": bno500, "device_id": "DEV-500", "facility_id": "F0001", "district_id": "D001", "device_send_ts": iso_now(), "records": recs500}
    for _ in range(4):
        send_batch(args.base_url, args.api_key, batch500, logger, expect_valid=True, transport=transport)

    expected = []
    for idx in range(100):
        cnum = base_child + 10000 + idx
        cid = f"SYN-{cnum:010d}"
        ra = build_vacc_record(
            rng, cnum, "F0010", "D001", f"E6-CONF-A-{idx}", "DEV-CL-A", "BCG", 1,
            child_profile={"caregiver_contact_token": f"SYN-PHONE-A{idx:03d}", "home_facility_id": "F0010"},
        )
        rb = build_vacc_record(
            rng, cnum, "F0020", "D001", f"E6-CONF-B-{idx}", "DEV-CL-B", "OPV", 1,
            child_profile={"birth_year_month": "2025-06", "home_facility_id": "F0020"},
        )
        send_batch(args.base_url, args.api_key, {"batch_no": f"E6-CONF-A-{idx}", "device_id": "DEV-CL-A", "facility_id": "F0010", "district_id": "D001", "device_send_ts": iso_now(), "records": [ra]}, logger, transport=transport)
        send_batch(args.base_url, args.api_key, {"batch_no": f"E6-CONF-B-{idx}", "device_id": "DEV-CL-B", "facility_id": "F0020", "district_id": "D001", "device_send_ts": iso_now(), "records": [rb]}, logger, transport=transport)
        expected.append({"child_id": cid, "expected_contact": f"SYN-PHONE-A{idx:03d}", "expected_birth": "2025-06", "expected_home_facility": "F0020"})

    (out_dir / "e6_expected_conflicts.json").write_text(json.dumps(expected, indent=2), encoding="utf-8")
    (out_dir / "summary.json").write_text(
        json.dumps({"mode": "e6", "normal_batches": 100, "resent_3pct": 3, "replayed_500_times": 3, "conflicting_children": 100}, indent=2),
        encoding="utf-8",
    )
    logger.close()


def run_d1(args: argparse.Namespace, transport: HttpTransport = http_json) -> None:
    out_dir = Path(args.out_dir)
    logger = AnnexCLogger(out_dir)
    rng = random.Random(777)
    rows = []
    for i in range(1, args.runs + 1):
        bno = f"D1-{int(time.time())}-{i:02d}"
        rec = build_vacc_record(rng, args.child_start + i, "F0001", "D001", bno, "DEV-D1", "BCG", 1)
        body_in = {"batch_no": bno, "device_id": "DEV-D1", "facility_id": "F0001", "district_id": "D001", "device_send_ts": iso_now(), "records": [rec]}
        st, body, lat, _ = send_batch(args.base_url, args.api_key, body_in, logger, max_retries=5, transport=transport)
        if st != 202:
            rows.append({"run": i, "record_id": rec["record_id"], "acked": False, "status": st})
            time.sleep(3)
            continue
        subprocess.run(["docker", "kill", args.kill_container], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.5)
        subprocess.run(["docker", "start", args.kill_container], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(6.0)
        rows.append({"run": i, "record_id": rec["record_id"], "acked": True, "ack_latency_ms": round(lat, 2), "handled_by": body.get("handled_by")})
    logger.close()
    summary = {"mode": "d1", "target_container": args.kill_container, "iterations": args.runs, "acked_count": sum(1 for r in rows if r["acked"]), "runs": rows}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> None:
    parser = argparse.ArgumentParser(description="NIDH Unified Synthetic Workload Harness")
    parser.add_argument("--mode", required=True, choices=["smoke", "e1", "e2", "const", "e3", "e6", "d1"])
    parser.add_argument("--base-url", default="https://localhost:8443")
    parser.add_argument("--api-key", default=os.getenv("NIDH_INGEST_API_KEY", DEFAULT_INGEST_API_KEY))
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=50)
    parser.add_argument("--duration", type=int, default=600)
    parser.add_argument("--rate", type=float, default=244.5, help="Target events/s for --mode const")
    parser.add_argument("--phase-name", default="opt_step_3x", help="Timeseries phase label for --mode const")
    parser.add_argument("--time-scale", type=float, default=1.0)
    parser.add_argument("--vus", type=int, default=200)
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--kill-container", default="nidh-broker-1")
    parser.add_argument("--child-start", type=int, default=1)
    parser.add_argument("--run-label", default="E1")
    parser.add_argument("--max-retries", type=int, default=4)
    parser.add_argument("--max-workers", type=int, default=20)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args(argv)
    {"smoke": run_smoke, "e1": run_e1, "e2": run_e2, "const": run_const, "e3": run_e3, "e6": run_e6, "d1": run_d1}[args.mode](args)


if __name__ == "__main__":
    main()
