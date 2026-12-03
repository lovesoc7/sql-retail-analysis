# SQL 리테일 분석 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** UCI Online Retail 표본(영국 고객 1,000명)을 SQLite SQL로 정제·현황·RFM·장바구니·연결 분석하고, 결과 CSV·그래프·캡처 카드·README가 갖춰진 GitHub 저장소를 만든다.

**Architecture:** `scripts/make_sample.py`가 원본(R 패키지 `onlineretail`의 .rda)에서 표본 DB를 만든다. 분석은 전부 `sql/*.sql`(SQLite 문법, sqliteonline.com에서 그대로 실행 가능)에 있고, `scripts/run_all.py`가 각 SQL을 실행해 `results/*.csv`로 저장한다. `scripts/make_figures.py`가 CSV로 그래프·캡처 카드·흐름도를 그린다.

**Tech Stack:** Python 3, sqlite3(표준), pandas, pyreadr, matplotlib(한글 폰트 Noto Sans CJK), pytest

**Spec:** `docs/2026-12-02-sql-retail-analysis-design.md`

## Global Constraints
- 모든 쿼리는 SQLite 3.25+ 문법(윈도우 함수 OK), 다른 DB 전용 함수 금지
- 표본: Country='United Kingdom', CustomerID 1,000명, `numpy.random.default_rng(42)`, 원본 행 그대로
- 정제 기준: InvoiceNo가 'C'로 시작하지 않음, CustomerID NOT NULL, Quantity > 0, UnitPrice > 0
- 분석 기준일(Recency): 정제 데이터의 MAX(InvoiceDate) 다음 날
- 장바구니: 최소 지지도 1%, 최소 신뢰도 50%, 향상도 내림차순
- 이미지: 1920×1080 PNG, 한글 표기
- 자격시험 응시·합격 관련 언급 금지

## Review Focus
- 한 주문에 같은 상품이 여러 줄 → 쌍 카운트 중복: DISTINCT (InvoiceNo, StockCode)로 처리돼야 함 (Task 3 테스트)
- 같은 StockCode의 Description이 여러 개 → 결과 표에 상품명 중복 행: 대표 이름 1개 (Task 3 테스트)
- 1회 구매 고객이 많아 F의 NTILE 경계가 같은 값을 쪼갬 → 등급 규칙은 점수 조합 기준으로 모든 고객이 정확히 1개 등급 (Task 2 테스트)
- sqliteonline.com에서 파일이 무거워 실행 불가 → DB 크기 15MB 미만, 각 SQL 파일이 단독 실행 가능 (Task 1·4 테스트)
- 단가 0원·수량 음수 행이 매출을 왜곡 → 정제 뷰에서 0건 (Task 1 테스트)

---

### Task 1: 표본 DB + 정제·현황 SQL

**Files:** Create `scripts/make_sample.py`, `data/retail_uk_1000.db`, `sql/01_cleaning.sql`, `sql/02_overview.sql`, `scripts/run_all.py`, `tests/test_sql.py`

**Interfaces:**
- Produces: 테이블 `transactions`(invoice_no, stock_code, description, quantity, invoice_date TEXT 'YYYY-MM-DD HH:MM:SS', unit_price, customer_id INTEGER, country); 뷰 `clean_tx`(+ amount = quantity*unit_price); `run_sql(path) -> list[pandas.DataFrame]`(파일 내 SELECT 결과들) in `scripts/run_all.py`

- [ ] Step 1: 테스트 작성 — `test_sample_shape`(고객 수 == 1000, 행 수 80,000~110,000, 파일 < 15MB), `test_clean_view`(clean_tx에서 'C%'·NULL·quantity<=0·unit_price<=0 각각 0건), `test_overview`(02 결과에 월 13개, 월 매출 합 == clean_tx amount 합)
- [ ] Step 2: `pytest -q` → FAIL
- [ ] Step 3: make_sample.py(원본 git clone allanvc/onlineretail → .rda 읽기 → 표본 → DB), 01·02 SQL, run_all.py 구현
- [ ] Step 4: `pytest -q` → PASS
- [ ] Step 5: commit

### Task 2: RFM 고객 세분화

**Files:** Create `sql/03_rfm.sql`; Modify `tests/test_sql.py`

**Interfaces:**
- Consumes: `clean_tx`
- Produces: 뷰 `rfm`(customer_id, recency, frequency, monetary, r_score, f_score, m_score, segment); 세그먼트 값: 'VIP','충성 고객','신규·유망','이탈 위험','휴면' (점수 규칙은 구현자 결정, SQL 주석에 명시)

- [ ] Step 1: 테스트 — `test_rfm_complete`(rfm 행 수 == clean_tx 고객 수, segment NULL 0건, 점수 1~5), `test_segment_summary`(세그먼트별 매출 비중 합 == 100±0.1)
- [ ] Step 2~5: FAIL 확인 → 구현(NTILE(5), CASE) → PASS → commit

### Task 3: 장바구니 분석 + 등급×장바구니

**Files:** Create `sql/04_basket.sql`, `sql/05_segment_basket.sql`; Modify `tests/test_sql.py`

**Interfaces:**
- Consumes: `clean_tx`, `rfm`
- Produces: 04 결과 컬럼(item_a, item_b, support, confidence, lift, pair_orders); 05 결과(segment, item_a, item_b, pair_orders)

- [ ] Step 1: 테스트 — `test_basket_rules`(규칙 ≥ 10개, support ≥ 0.01, confidence ≥ 0.5, lift를 pandas로 독립 계산한 값과 오차 < 1e-6, 같은 상품쌍 중복 이름 없음), `test_segment_basket`(VIP 행 ≥ 1)
- [ ] Step 2~5: FAIL → 구현(DISTINCT 주문-상품 CTE, a.stock_code < b.stock_code 셀프 조인, 상품명은 stock_code별 최빈 description) → PASS → commit

### Task 4: 그래프·캡처 카드·흐름도

**Files:** Create `scripts/make_figures.py`, `results/*.csv`, `results/figures/*.png`

**Interfaces:**
- Consumes: `run_sql`, 모든 SQL 파일
- Produces: `results/figures/` — `flow.png`, `schema.png`, `monthly_sales.png`, `rfm_segments.png`, `basket_top_rules.png`, 단계별 `card_01_cleaning.png` ~ `card_05_segment_basket.png`(왼쪽 SQL·오른쪽 결과 표)

- [ ] Step 1: 테스트 — `test_figures`(위 파일 전부 존재, 각 1920×1080)
- [ ] Step 2~5: FAIL → 구현 → PASS → 이미지 직접 열어 한글 깨짐·잘림 확인 → commit

### Task 5: README + 최종 검증

**Files:** Create `README.md`, `.gitignore`, `requirements.txt`, `LICENSE`(코드 MIT, 데이터 출처 CC BY 4.0 표기)

- [ ] Step 1: README 섹션 — 개요 / 데이터 / 분석 흐름(flow.png) / 결과(그래프·실제 수치는 CSV에서) / 인사이트 & 제안 / 실행 방법(SQLite Online 단계별) / 사용한 SQL 기법 ↔ 학습 내용 표 / 프로젝트 구조 / 팀
- [ ] Step 2: 깨끗한 폴더에서 `python scripts/make_sample.py && python scripts/run_all.py && python scripts/make_figures.py && pytest -q` → 전부 PASS, README 수치 == CSV
- [ ] Step 3: 최종 commit
