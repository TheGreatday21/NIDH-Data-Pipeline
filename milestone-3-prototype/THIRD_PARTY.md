# Third-Party Components, Container Images & Libraries (`THIRD_PARTY.md`)

In accordance with Part C (Section C6), every third-party container image, open-source software library, and tool used in the NIDH Milestone 3 prototype is listed below with its upstream source and license.

---

## 1. Container Base Images

| Component | Image Tag | Upstream Source | License |
| :--- | :--- | :--- | :--- |
| **CockroachDB** | `cockroachdb/cockroach:v24.1.7` | https://github.com/cockroachdb/cockroach | Business Source License (BSL) 1.1 / CockroachDB Core (v24.1) |
| **Apache Kafka (KRaft)** | `apache/kafka:3.9.1` | https://github.com/apache/kafka | Apache License 2.0 |
| **Valkey** | `valkey/valkey:8-alpine` | https://github.com/valkey-io/valkey | BSD 3-Clause License |
| **Nginx** | `nginx:1.27-alpine` | https://nginx.org/ | 2-Clause BSD License |
| **Python Runtime** | `python:3.12-slim` | https://www.python.org/ | Python Software Foundation License (PSF-2.0) |
| **Prometheus** | `prom/prometheus:v2.54.1` | https://github.com/prometheus/prometheus | Apache License 2.0 |
| **Grafana** | `grafana/grafana:11.2.2` | https://github.com/grafana/grafana | GNU Affero General Public License v3.0 (AGPL-3.0) |

---

## 2. Python Libraries

| Library | Version | Upstream Source | License |
| :--- | :--- | :--- | :--- |
| **FastAPI** | `0.115.6` | https://github.com/fastapi/fastapi | MIT License |
| **Uvicorn** | `0.32.1` | https://github.com/encode/uvicorn | BSD 3-Clause License |
| **Pydantic** | `2.10.3` | https://github.com/pydantic/pydantic | MIT License |
| **confluent-kafka-python** | `2.6.1` | https://github.com/confluentinc/confluent-kafka-python | Apache License 2.0 |
| **psycopg / psycopg-pool** | `3.2.3` / `3.2.4` | https://github.com/psycopg/psycopg | GNU Lesser General Public License v3.0 (LGPL-3.0) |
| **redis-py** *(Valkey client)* | `5.2.1` | https://github.com/redis/redis-py | MIT License |
| **PyJWT** | `2.10.1` | https://github.com/jpadilla/pyjwt | MIT License |
| **prometheus-client** | `0.21.1` | https://github.com/prometheus/client_python | Apache License 2.0 |

---

## 3. System Utilities & Diagramming Format

| Tool / Format | Upstream Source | License |
| :--- | :--- | :--- |
| **Docker / Docker Compose** | https://docs.docker.com/compose/ | Apache License 2.0 |
| **OpenSSL** *(self-signed cert generation)* | https://www.openssl.org/ | Apache License 2.0 |
| **Draw.io / diagrams.net XML Schema** | https://github.com/jgraph/drawio | Apache License 2.0 |
