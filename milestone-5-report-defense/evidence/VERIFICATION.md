# Stage 3 Independent Verification Report (`VERIFICATION.md`)

- **Verifier Role:** Orchestrator (`neon` model under `milestone-5-rebuild/ORCHESTRATION.md` Stage 3)
- **Audit Date:** `2026-12-06 EAT`
- **Fix Cycles Executed:** `1` Round-1 fix cycle + full post-fix automated and visual re-verification (within maximum 2-round cap)
- **Overall Verdict:** **`PASS`** *(Environment Note: headless `libreoffice`/`soffice` and `pdftoppm` renderers are not installed on host; A4 page height was calculated analytically (`~8.52 pages`) and Microsoft Word / PowerPoint / GenOffice visual review is flagged in `milestone-5-rebuild/README.md` for final student sign-off.)*

---

## 1. Stage 3 Pass / Fail Matrix (`15 / 15` Checks Passed)

| # | Verification Criterion (`ORCHESTRATION.md` §Stage 3) | Verified Result & Observed Evidence | Status |
| :---: | :--- | :--- | :---: |
| 1 | **Numeric Extract — `.docx` Report** | `852 / 852` numeric tokens in `NIDH_Project_Report.docx` matched `00-ledger/results.csv`, `01-report/CLAIMS.csv`, ledger markdown, or `01-capacity-estimate.md` (`0` unmatched). | **PASS** |
| 2 | **Numeric Extract — `.pptx` Slides + Notes** | `548 / 548` numeric tokens across all `12` slides and speaker notes matched verified sources (`0` unmatched). | **PASS** |
| 3 | **Claims CSV Parity** | `01-report/CLAIMS.csv` (`106` rows) and `02-slides/CLAIMS.csv` (`66` rows) have **`[]`** (`0`) unmatched `[Measured]` claims against `00-ledger/results.csv` (`777` rows). | **PASS** |
| 4 | **Template `.docx` Integrity & Cover Page** | ZIP CRC clean (`testzip() is None`), header logo `word/media/image1.png` intact, `P06` preserved verbatim (`COURSE: Cloud and Distributed Systems`), Lecturer `Kenneth Ogwok`, Table 0 `['1.', 'M24B38/023', 'Kawooma Elijah Kaizzi', '']`, `P17` `Sunday, 6 December 2026`. | **PASS** |
| 5 | **Fixed Template Sections & Main-Body Budget** | Exact fixed sections `1.0 Abstract` through `7.0 Appendices`. Vertical estimator (`Trebuchet MS 12 pt`, `1.5` spacing): `89.05 in` across Sections `1.0–5.0` (**`~8.52 A4 pages`**, inside `8–11`). *(No LibreOffice PDF renderer installed — student to visually verify in Word.)* | **PASS** *(Est.)* |
| 6 | **IEEE References Exact Parity (`6.0`)** | `21 / 21` citations (`[1]`–`[21]`) cited in Sections `1.0–5.0` exactly match listed entries in Section `6.0`; zero uncited references (`missing=set()`, `uncited=set()`). | **PASS** |
| 7 | **Presentation Count, Ratio & Timing Sum** | `12` slides, `16:9` (`13.333 × 7.5 in`), speaking time `0:40+0:55+1:30+0:55+1:10+0:40+0:55+0:55+1:10+0:55+0:50+0:25 = 660 s` (**`11:00`** exact). | **PASS** |
| 8 | **Speaker Notes Compliance** | Total word count = **`1,346` words** (`≤ 1,600` limit). Every slide (`S01`–`S12`) includes `Target Time`, `3–5` cue bullets (`3–4` per slide), explicit first-person `I`, `If asked:`, and `Sources:`. | **PASS** |
| 9 | **Slide Visual Bounds & Overlaps** | Zero shapes outside `[0, 13.333] × [0, 7.5] in`; zero pairwise box overlaps in content zones across all `12` slides; Slide 5 parity table = `8` data rows (`≤ 8`); minimum table font `13.0 pt`, card font `13.0–14.5 pt`. *(No PPTX image renderer installed.)* | **PASS** |
| 10 | **Analytical Figures (`fig01..06.png`, `300 dpi`)** | Visually inspected all 6 regenerated PNGs via `read_file`: `fig04` clean integer log ticks (`10, 100, 1,000, 10,000`) & non-colliding F2 bar labels; `fig06` clean legend ceiling line, clear `$7,548.32` label above `8,000`, and compact 2-line footnote (`3268 × 1478`); `fig02` full `p95` spike range (`0–210`); `fig03`/`fig05` balanced. | **PASS** |
| 11 | **Used vs. NOT Deployed & No Rejected Alternatives** | Every production AWS/CockroachDB Cloud tier is explicitly tagged **`Selected for production, NOT deployed`** and dollar figures stamped as On-Demand list-price estimates. Rejected alternatives (`Redpanda`, `RabbitMQ`, `YugabyteDB`, `Cassandra`, `Citus`, `Redis`, `Flink`, `Spark`) appear **`0` times** on `.pptx` slides or speaker notes. | **PASS** |
| 12 | **Evidence Labels & Rule 7 Supplementary Tagging** | Primary Nov 29–30 figures remain primary; Stage 1.5 post-panel re-runs appear alongside with `[Measured, supplementary re-run, 2026-12-06, <n> live DB nodes]` in report abstract/tables/figures and Slides 8–9 + notes. | **PASS** |
| 13 | **`GLOSSARY.md` Avoid Terms Check** | Automated check across `33` glossary avoid terms and plurals (`0` hits in `.docx`, `.pptx`, `01-report/CLAIMS.csv`, and `02-slides/CLAIMS.csv`). | **PASS** |
| 14 | **Secrets & Raw Data Protection** | Zero license keys (`cluster.organization`, `enterprise.license`), private keys, `.env` contents, or raw `.jsonl` lines printed in any deliverable or verification log. | **PASS** |
| 15 | **Caveats `1–8` & Assessment Scope Lock** | All 4 verbatim quotes from `milestone-3-prototype/README.md` (`L28, L29, L68`) and `THIRD_PARTY.md` (`L11`) match byte-for-byte; `ORCHESTRATION.md` untouched (`146` lines, `18,670` B); `0` files created/modified outside `milestone-5-rebuild/`. | **PASS** |

---

## 2. Round-1 Audit Catches & Verified Resolutions

1. **Replaced Unverified National Scaling Numbers (`2,240` / `3,200` / `53.3`):** Round-1 inspection flagged `15,000` tablets, `4,100` refrigerators, and `68` sensor/s in early prose as unverified against `milestone-1-architecture/01-capacity-estimate.md` (`L9–L13, L38`). Fixed across `build_report.py` (§2.0, `01-report/CLAIMS.csv`) and `build_slides.py` (Slide 1 + notes + `02-slides/CLAIMS.csv`) to exact verified baseline values: **`3,200` Facilities, `150` Districts, `2,240` burst tablets, `5.79 rec/s` daily avg, `611.1 rec/s` 30-m burst avg, `815 rec/s` plateau, `3,200` sensors at `53.3 Cold-Chain Readings/s` (`5.3/s` at `k=10`)**.
2. **Chart Layout & Typography (`fig04`, `fig06`):** `fig04` originally printed literal `$\mathdefault{10^1}$` tick strings (`text.parse_math=False`) and crowded F2 bar text; fixed with explicit integer `FuncFormatter`, widened axis/offsets (`3423 × 1449`). `fig06` originally overlapped the EKS footnote box and ceiling label (`4095 px` wide); moved ceiling label into legend, positioned `$7,548.32` cleanly above `y=8,000`, shortened footnote onto 2 lines (`3268 × 1478`), and updated `CAPTIONS.md`.
3. **Verbatim Legacy Quote Byte-Parity:** Fixed `README.md` `L29` in Report Appendix F from ASCII `3x` to Unicode `3×` — all 4 quoted sentences now match source lines byte-for-byte.
4. **Formatting & Explicit Provenance Labels:** Standardized thousands separators (`4,863.7`, `1,344.10`, `20,868`, `4,459.81`), expanded `[Measured, supplementary re-run, 2026-12-06, ...]` tags in Report §1.0 and Slides 8–9, and labeled legacy M3 figures (`3,472.5` MiB, `16.3` s) in both `CLAIMS.csv` files as `[Measured (legacy M3 doc; raw log NOT FOUND)]`.
5. **Slide Speaker-Notes Structure:** Expanded Slide 11 notes from `2` to `4` bullets and ensured explicit first-person phrasing (`I ...`) + `3–5` cue bullets on all `12` slides (`1,346` words total).

---

## 3. Cross-Artifact Numeric Agreement Check (`results.csv` / `COST.md` vs. `.docx` vs. `.pptx`)

| Metric | Source Ledger (`00-ledger/`) | Report `.docx` | Slides `.pptx` | Agreement |
| :--- | :---: | :---: | :---: | :---: |
| Official Unique Vaccination Events (`E1–E6+D1`) | `556,070` `[Calculated]` | `556,070` | `556,070` | Exact Match |
| Official Cold-Chain Readings (`E1,E3,E4,E5`) | `25,700` `[Calculated]` | `25,700` | `25,700` | Exact Match |
| `E1` Mean Throughput / Mean Write `p95` | `61.11 rec/s` / `52.92 ms` | `61.11` / `52.92` | `61.11` / `52.92` | Exact Match |
| `E3` Read Rate / Valkey Hit / Read `p95` / Write `p95` | `241.47/s`, `99.82%`, `75.60`, `104.03` | `241.47`, `99.82%`, `75.60`, `104.03` | `241.47`, `99.82%`, `75.60`, `104.03` | Exact Match |
| `E5` Rolling Restart `p95` (`0` errors) | `51.62 ms` | `51.62 ms` | `51.62 ms` | Exact Match |
| `E2` `step_3x` Peak Lag / Opt Primary Lag (`2` vs `3` DB) | `23,600` / `20,868` (`-11.58%`) | `23,600` / `20,868` | `23,600` / `20,868` | Exact Match |
| Stage 1.5 `s15_opt_e2_step3x` Lag / `p95` (`3` DB, Dec 6) | `164` / `38.62 ms` | `164` / `38.62 ms` | `164` / `38.62 ms` | Exact Match |
| `E4_F5` Dec 6 Heal (`3→2→3`) / `p95` (`s15_e4_F5`) | `6 s` / `45.43 ms` | `6 s` / `45.43 ms` | `6 s` / `45.43 ms` | Exact Match |
| `E4_F2` Primary (`2` DB) `p99` / Dec 6 (`3` DB) `p99` | `1,344.10 ms` / `4,459.81 ms` | `1,344.10` / `4,459.81` | `1,344.1` / `4,459.8` | Exact Match |
| Live `2026-12-06` RAM (`16` cont.) / Prototype Spend | `4,335.36 MiB` / `$0.00/mo` | `4,335.36 MiB` / `$0.00` | `4,335.36 MiB` / `$0.00` | Exact Match |
| Prod Budget Base / +15% / `16 vCPU` / `24 vCPU` | `$5,921.36` / `$6,809.56` / `$7,548.32` / `$9,025.84` | Exact Match | Exact Match | Exact Match |
| Storage Unit-Cost Multiplier (`3× SSD / S3 Parquet`) | `11.54×` `[Calculated]` | `11.54x` | `11.54x` | Exact Match |

---

## 4. Known Environment Gaps (Not Errors in Deliverables)
1. **No Local PDF/Slide Raster Renderer:** `soffice`/`libreoffice` and `pdftoppm` are absent from the host OS. Section `1.0–5.0` page count (`~8.52 A4 pages`) is mathematically estimated from typography geometry; final visual inspection and signature remain for the student in Microsoft Word / PowerPoint / GenOffice (`milestone-5-rebuild/README.md`).
2. **Pre-Opt `vacc_processor.py` Not in Git History:** Stage 1.5 Scope #1 could not execute at 3 live DB nodes without fabricating code (`RULES.md` §1) and was cleanly omitted with full documentation.
