# 🛒 SQL로 읽는 온라인 쇼핑몰 고객과 장바구니

> **실제 거래 데이터 9만 행을 SQL만으로 정제·분석해, 핵심 고객 집단과 "함께 팔리는 상품"을 찾아낸 미니 프로젝트**
>
> 세종대학교 전공심화학습공동체(2026-2) 팀 **ASAP** — SQLD·ADsP 학습 내용을 실제 데이터에 적용한 결과물

![분석 흐름](results/figures/flow.png)

<br>

## 📌 한눈에 보기

| | 결과 |
|---|---|
| 🧹 **정제** | 원본 91,416행 → 분석용 84,202행 (취소·비회원·반품 등 7,214행 제거) |
| 👑 **고객 집중도** | **VIP 고객 21%(210명)가 전체 매출의 66.5%** 를 만든다 |
| 🛍️ **장바구니** | 같은 시리즈의 **색상·디자인만 다른 상품**이 한 주문에 함께 담긴다<br>예) 핑크 폴카도트 점보백을 산 주문의 **69%** 가 레드 레트로스팟 점보백도 구매 (향상도 6.8) |
| 🔗 **등급 × 장바구니** | VIP·충성 고객은 **점보백 조합**이 1위, 신규·유망 고객은 **크리스마스 장식 조합**이 1위 (신규·유망은 주문 172건이라 참고용) |

<br>

## 1. 프로젝트 개요

**질문**
1. 매출은 언제, 어떤 상품에서 나오는가?
2. 매출을 만드는 핵심 고객은 누구이고, 떠나가는 고객은 누구인가? → **RFM 고객 세분화**
3. 고객은 어떤 상품을 함께 사는가? → **장바구니 분석(연관 규칙)**
4. 고객 등급마다 함께 사는 상품이 다른가? → **두 분석의 연결**

**원칙**
- 모든 분석은 **SQL(SQLite)** 로 수행 — 설치 없이 [SQLite Online](https://sqliteonline.com)에서 그대로 실행 가능
- 각 SQL 파일 머리말에 **목적 · 사용 기법 · 관련 학습 내용**을 기록
- 결과 수치는 모두 쿼리 실행 결과(`results/*.csv`)에서 나오며, 테스트로 SQL 결과를 독립 계산과 대조

<br>

## 2. 데이터

![데이터 구조](results/figures/schema.png)

- **출처**: [UCI Machine Learning Repository — Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail) (Daqing Chen, 2015, CC BY 4.0)
  - 영국의 온라인 선물용품 쇼핑몰, 2010-12-01 ~ 2011-12-09 전체 거래 541,909행 (고객 다수가 도매상)
- **표본**: 영국 고객 **1,000명**을 무작위 추출(고정 시드 42) + 비회원 주문 5% → **91,416행**
  - 원본의 '지저분한' 행(취소 주문, 고객번호 없음, 음수 수량)을 **일부러 그대로 둠** → SQL 정제 과정을 직접 수행
  - 500명 표본은 장바구니 규칙 하나가 약 20건 주문에 기대어 표본마다 결과가 크게 흔들려, 근거가 2배인 1,000명을 선택
- 파일: [`data/retail_uk_1000.db`](data/retail_uk_1000.db) (SQLite, 약 9MB) · 생성 코드: [`scripts/make_sample.py`](scripts/make_sample.py)

<br>

## 3. 분석 과정과 결과

### STEP 1 · 데이터 정제 — [`sql/01_cleaning.sql`](sql/01_cleaning.sql)
취소 주문(`'C'`로 시작), 고객번호 `NULL`, 수량·단가 0 이하 행을 `WHERE`로 걸러 **정제 뷰 `clean_tx`** 를 만든다.

![STEP 1](results/figures/card_01_cleaning.png)

| 구분 | 행 | 주문 | 고객 |
|---|---:|---:|---:|
| 정제 전 | 91,416 | 5,155 | 1,000 |
| 정제 후 | 84,202 | 4,199 | 992 |

> 취소 1,751행 · 비회원 5,474행 · 수량 0 이하 1,829행 · 단가 0 이하 122행 (일부 중복)

### STEP 2 · 매출 현황 — [`sql/02_overview.sql`](sql/02_overview.sql)

![월별 매출](results/figures/monthly_sales.png)

- 9~11월 월평균 매출(£239k)이 1~6월 월평균(£120k)의 약 2배 → **연말 선물 시즌**에 매출이 집중 (최고: 2011-11, £269k)
- 매출 1위 상품: REGENCY CAKESTAND 3 TIER (£33.6k) · 매출 상위 10개 중 가장 자주 주문된 상품: WHITE HANGING HEART T-LIGHT HOLDER (468건)

### STEP 3 · RFM 고객 세분화 — [`sql/03_rfm.sql`](sql/03_rfm.sql)
고객별 **R**ecency(마지막 구매 후 경과일) · **F**requency(주문 수) · **M**onetary(구매액)를 계산하고, `NTILE(5)` 로 1~5점을 매긴 뒤 `CASE` 로 5개 등급을 나눈다.

| 등급 | 규칙 | 의미 |
|---|---|---|
| VIP | R≥4, F≥4, M≥4 | 최근에, 자주, 많이 사는 핵심 고객 |
| 이탈 위험 | R≤2, F≥3 | 예전엔 자주 샀지만 최근 발길이 끊김 |
| 충성 고객 | F≥3 | 꾸준히 재구매 |
| 신규·유망 | R≥4 | 최근 구매했지만 아직 횟수가 적음 |
| 휴면 | 그 외 | 오래전 몇 번 사고 끊김 |

![RFM](results/figures/rfm_segments.png)

| 등급 | 고객 수 | 고객 비중 | 평균 경과일 | 평균 주문 수 | 매출 비중 |
|---|---:|---:|---:|---:|---:|
| VIP | 210 | 21.2% | 12일 | 11.2회 | **66.5%** |
| 충성 고객 | 164 | 16.5% | 35일 | 4.7회 | 15.9% |
| 휴면 | 436 | 44.0% | 169일 | 1.3회 | 9.6% |
| 이탈 위험 | 78 | 7.9% | 123일 | 4.5회 | 5.1% |
| 신규·유망 | 104 | 10.5% | 16일 | 1.7회 | 2.8% |

### STEP 4 · 장바구니 분석 — [`sql/04_basket.sql`](sql/04_basket.sql)
같은 주문 안의 상품 쌍을 **셀프 조인**으로 만들고, 연관 규칙 지표를 SQL로 직접 계산한다.

| 지표 | 계산 | 해석 |
|---|---|---|
| 지지도 (support) | A·B 함께 산 주문 / 전체 주문(상품 1개 이상, 4,183건) | 얼마나 흔한 조합인가 |
| 신뢰도 (confidence) | A·B 함께 산 주문 / A를 산 주문 | A를 사면 B도 살 확률 |
| 향상도 (lift) | 신뢰도 / B의 구매 비율 | 1보다 크면 우연보다 자주 함께 팔림 |

기준: 지지도 ≥ 1%, 신뢰도 ≥ 50% → **규칙 181개**

![장바구니 Top 10](results/figures/basket_top_rules.png)

- 상위 규칙 대부분이 **같은 시리즈의 다른 색상·디자인** (점보백, 런치백, 하트 T-라이트 홀더 …)
- 가장 강한 연관(향상도 Top 5)은 모두 허브 마커 세트(파슬리·차이브·타임·로즈마리) — 향상도 약 71, 하나를 사면 85~96% 확률로 다른 하나도 구매

### STEP 5 · 등급별 장바구니 — [`sql/05_segment_basket.sql`](sql/05_segment_basket.sql)
`clean_tx` 와 `rfm` 을 **조인**하고 `ROW_NUMBER() OVER (PARTITION BY segment)` 로 등급별 인기 조합 Top 3를 뽑는다.

![STEP 5](results/figures/card_05_segment_basket.png)

| 등급 | 주문 수 | 가장 많이 함께 산 조합 |
|---|---:|---|
| VIP | 2,337 | Jumbo Bag Pink Polkadot + Jumbo Bag Red Retrospot (103건) |
| 충성 고객 | 762 | Jumbo Bag Pink Polkadot + Jumbo Bag Red Retrospot (35건) |
| 휴면 | 558 | Red + White Hanging Heart T-Light Holder 외 2개 조합 (각 18건, 공동 1위) |
| 이탈 위험 | 354 | Party Bunting + White Hanging Heart T-Light Holder (16건) |
| 신규·유망 | 172 | Wooden Heart + Wooden Star Christmas Scandinavian (8건) |

> 등급마다 주문 수가 크게 달라 조합 건수를 등급끼리 직접 비교할 수는 없다. 주문이 적은 등급(신규·유망, 이탈 위험)의 결과는 몇십 건 이하에 기대므로 **경향을 보는 참고용**이다.

<br>

## 4. 💡 인사이트 & 제안

| 발견 | 제안 |
|---|---|
| VIP 21%가 매출의 2/3를 만든다 | VIP 전용 혜택(대량 구매 할인, 신상품 우선 안내)으로 **이탈 방지**가 최우선 |
| 같은 시리즈 상품이 함께 팔린다 | 상품 상세 페이지에 **"같은 시리즈 다른 색상"** 추천, **세트 묶음 상품** 구성 |
| 이탈 위험 78명은 평균 4.5회 구매했던 고객 | 예전에 함께 샀던 상품(파티 장식·T-라이트 홀더) 기반 **재구매 쿠폰** 발송 |
| 신규·유망 고객의 1위 조합은 크리스마스 장식 (주문 172건, 참고용) | 시즌 상품으로 유입된 고객에게 **다음 시즌 상품** 안내 → 충성 고객으로 전환 (더 많은 데이터로 확인 필요) |
| 매출이 9~11월에 집중 | 재고·마케팅 예산을 **연말 시즌 전**에 준비 |

> ⚠️ 한계
> - 2010~2011년 영국 한 쇼핑몰의 1,000명 표본 결과이며, 고객 다수가 도매상이다. 고객 1명(17450)이 전체 매출의 약 10%를 차지해 VIP 매출 비중에도 영향을 준다.
> - 표본을 바꾸면 개별 상품 순위는 달라질 수 있다. 개발 과정에서 다른 무작위 표본으로도 "같은 시리즈 동반 구매" 경향을 확인했다(그 비교 코드는 저장소에 포함하지 않음).
> - 매출·RFM 금액에는 우편료(POST) 등 상품이 아닌 코드가 포함된다(전체의 약 0.5%). 장바구니 분석에서는 실제 상품 코드만 사용했다.

<br>

## 5. 직접 실행해 보기

### 방법 A — 설치 없이 브라우저에서 (SQLite Online)
1. [`data/retail_uk_1000.db`](data/retail_uk_1000.db) 를 내려받는다.
2. [sqliteonline.com](https://sqliteonline.com) 에 접속해 왼쪽 메뉴 **SQLite** 아래의 📂(Open DB) 아이콘으로 파일을 연다. (SQLite 3.54 — 윈도우 함수 지원 확인)
3. `sql/01_cleaning.sql` → `05_segment_basket.sql` 순서로 내용을 붙여넣고 실행한다.
   (01이 `clean_tx`, 03이 `rfm`, 04가 `basket_rules` 뷰를 만들기 때문에 순서대로 실행)

### 방법 B — Python으로 전체 재현
```bash
pip install -r requirements.txt
python scripts/make_sample.py    # 원본 다운로드 → 표본 DB 생성 (선택: DB가 이미 포함됨)
python scripts/run_all.py        # 모든 SQL 실행 → results/*.csv
python scripts/make_figures.py   # 그래프·캡처 카드 → results/figures/*.png
pytest -q                        # SQL 결과 검증 테스트 (pandas 독립 계산과 대조)
```

<br>

## 6. 사용한 SQL 기법 ↔ 학습 내용

| SQL 기법 | 사용한 곳 | 학습 내용 |
|---|---|---|
| `WHERE` · `LIKE` · `IS NULL` · `CASE` | 01 정제 | SQLD 6강 NULL 함수 · 7강 WHERE 절 |
| `CREATE VIEW` | 01, 03, 04 | SQLD 3강 DDL |
| 문자열·날짜 함수 (`SUBSTR`, `JULIANDAY`, `TRIM`) | 02, 03 | SQLD 5강 SELECT 문, 함수 |
| `GROUP BY` · 집계 함수 · `COUNT(DISTINCT)` | 02, 03, 04 | SQLD 8강 GROUP BY·HAVING · 17강 그룹 함수 |
| `ORDER BY` · `LIMIT` (Top N) | 02, 04, 05 | SQLD 9강 ORDER BY · 19강 Top N 쿼리 |
| `WITH` (CTE) · 스칼라 서브쿼리 | 03, 04, 05 | SQLD 12~15강 서브쿼리 |
| 윈도우 함수 (`NTILE`, `ROW_NUMBER`, `MIN() OVER`) | 03, 04, 05 | SQLD 18강 윈도우 함수 |
| `UNION ALL` | 01, 04 | SQLD 16강 집합 연산자 |
| 조인 · **셀프 조인** · `CROSS JOIN` | 04, 05 | SQLD 9~11강 조인 · 20강 셀프 조인 |
| 지지도 · 신뢰도 · 향상도 | 04, 05 | ADsP 3과목 연관 분석 |
| 고객 세분화 (RFM) | 03 | ADsP 3과목 군집 분석 (고객 세분화 개념) |
| 분석 기획 → 데이터 준비 → 분석 → 인사이트 | 전체 | ADsP 2과목 분석 방법론 (CRISP-DM) |

<br>

## 7. 프로젝트 구조

```
sql-retail-analysis/
├── README.md
├── data/
│   └── retail_uk_1000.db          # 분석용 SQLite DB (transactions 테이블)
├── sql/
│   ├── 01_cleaning.sql            # 정제 → clean_tx 뷰
│   ├── 02_overview.sql            # 월별 매출 · 상위 상품
│   ├── 03_rfm.sql                 # RFM 점수·등급 → rfm 뷰
│   ├── 04_basket.sql              # 연관 규칙 → basket_rules 뷰
│   └── 05_segment_basket.sql      # 등급별 장바구니
├── scripts/
│   ├── make_sample.py             # 원본 → 표본 DB (재현용, 시드 42)
│   ├── run_all.py                 # SQL 실행 → results/*.csv
│   └── make_figures.py            # 그래프 · 캡처 카드 · 다이어그램
├── results/
│   ├── *.csv                      # 쿼리 결과
│   └── figures/*.png              # 1920×1080 이미지
├── tests/test_sql.py              # 결과 검증 (정제 조건, RFM 완전성, 연관 지표 독립 계산)
└── docs/                          # 설계 문서
```

<br>

## 8. 팀

| 이름 | 소속 | 역할 |
|---|---|---|
| 맹재형 (팀장) | 지능기전공학부 | 전체 일정 관리 · 학습 일정 작성 · 미니프로젝트 총괄 ([@lovesoc7](https://github.com/lovesoc7)) |
| 김승한 | 국방AI로봇융합공학과 | 보고서 작성 · 학습 자료 정리 · 팀 내부 소통 관리 |
| 이태윤 | 공과계열 | 발표 자료 제작 · 발표 자료 정리 · 프로젝트 문서화 |

<sub>그래프와 이미지는 SQL 실행 결과(CSV)를 Python(matplotlib)으로 시각화한 것입니다. 데이터: Chen, D. (2015). Online Retail. UCI Machine Learning Repository. https://doi.org/10.24432/C5BW33 (CC BY 4.0)</sub>
