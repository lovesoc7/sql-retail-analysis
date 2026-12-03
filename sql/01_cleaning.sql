/* =====================================================================
   01. 데이터 정제 (Data Cleaning)
   ---------------------------------------------------------------------
   목적   : 원본 거래 데이터에서 분석에 쓸 수 없는 행을 걸러낸다.
   기법   : WHERE 조건, LIKE, IS NULL, CASE, 집계 함수, VIEW 생성
   학습   : SQLD 6강(NULL 함수) · 7강(WHERE 절) · 3강(DDL - CREATE VIEW)
   ===================================================================== */

-- (1) 원본 상태 점검: 어떤 '지저분한' 행이 얼마나 있는가?
SELECT
    COUNT(*)                                                   AS total_rows,
    SUM(CASE WHEN invoice_no LIKE 'C%'   THEN 1 ELSE 0 END)    AS cancelled_rows,
    SUM(CASE WHEN customer_id IS NULL    THEN 1 ELSE 0 END)    AS no_customer_rows,
    SUM(CASE WHEN quantity <= 0          THEN 1 ELSE 0 END)    AS non_positive_qty,
    SUM(CASE WHEN unit_price <= 0        THEN 1 ELSE 0 END)    AS non_positive_price
FROM transactions;

-- (2) 정제 뷰 생성: 취소 주문·비회원·수량/단가 0 이하 제외, 매출액(amount) 계산
DROP VIEW IF EXISTS clean_tx;
CREATE VIEW clean_tx AS
SELECT
    invoice_no,
    stock_code,
    TRIM(description)          AS description,
    quantity,
    invoice_date,
    unit_price,
    customer_id,
    quantity * unit_price      AS amount
FROM transactions
WHERE invoice_no NOT LIKE 'C%'
  AND customer_id IS NOT NULL
  AND quantity   > 0
  AND unit_price > 0;

-- (3) 정제 전·후 비교
SELECT '정제 전' AS stage, COUNT(*) AS rows, COUNT(DISTINCT invoice_no) AS orders,
       COUNT(DISTINCT customer_id) AS customers
FROM transactions
UNION ALL
SELECT '정제 후', COUNT(*), COUNT(DISTINCT invoice_no), COUNT(DISTINCT customer_id)
FROM clean_tx;
