/* =====================================================================
   04. 장바구니 분석 (Market Basket Analysis / 연관 규칙)
   ---------------------------------------------------------------------
   목적   : "A를 산 주문은 B도 함께 산다" 규칙을 찾는다.
   지표   : 지지도(support)   = A·B를 함께 산 주문 수 / 전체 주문 수(상품 1개 이상)
            신뢰도(confidence) = A·B를 함께 산 주문 수 / A를 산 주문 수
            향상도(lift)       = 신뢰도 / (B를 산 주문 수 / 전체 주문 수)
                                 → 1보다 크면 '우연보다 자주' 함께 팔림
   기준   : 지지도 ≥ 1%, 신뢰도 ≥ 50% (결과: 향상도 Top 5, 지지도 Top 10)
   기법   : WITH(CTE), DISTINCT, 셀프 조인, 스칼라 서브쿼리, ROW_NUMBER, UNION ALL, Top N
   학습   : SQLD 9~11강(조인) · 15강(스칼라 서브쿼리) · 16강(집합 연산자)
            · 18강(윈도우 함수) · 19강(Top N) · 20강(셀프 조인)
            ADsP 3과목(연관 분석 - 지지도·신뢰도·향상도)
   선행   : 01_cleaning.sql (clean_tx 뷰)
   ===================================================================== */

DROP VIEW IF EXISTS basket_rules;
CREATE VIEW basket_rules AS
WITH
-- 실제 상품만 (우편료 POST, 수수료 등 숫자로 시작하지 않는 코드 제외), 주문-상품 중복 제거
order_items AS (
    SELECT DISTINCT invoice_no, stock_code
    FROM clean_tx
    WHERE stock_code GLOB '[0-9]*'
),
-- 상품별 대표 이름 (가장 많이 쓰인 상품명 1개)
names AS (
    SELECT stock_code, description FROM (
        SELECT stock_code, description,
               ROW_NUMBER() OVER (PARTITION BY stock_code ORDER BY COUNT(*) DESC, description) AS rn
        FROM clean_tx
        GROUP BY stock_code, description
    ) WHERE rn = 1
),
item_orders AS (
    SELECT stock_code, COUNT(*) AS n_orders FROM order_items GROUP BY stock_code
),
-- 같은 주문 안의 상품 쌍 (셀프 조인, A < B 로 중복 쌍 방지)
pairs AS (
    SELECT a.stock_code AS code_a, b.stock_code AS code_b,
           COUNT(*) AS pair_orders
    FROM order_items a
    JOIN order_items b
      ON a.invoice_no = b.invoice_no
     AND a.stock_code < b.stock_code
    GROUP BY a.stock_code, b.stock_code
),
total AS (SELECT COUNT(DISTINCT invoice_no) AS n FROM order_items),
-- 방향이 있는 규칙: A→B 와 B→A 를 모두 만든다
directed AS (
    SELECT code_a, code_b, pair_orders FROM pairs
    UNION ALL
    SELECT code_b, code_a, pair_orders FROM pairs
)
SELECT
    d.code_a,
    na.description                                          AS item_a,
    d.code_b,
    nb.description                                          AS item_b,
    d.pair_orders,
    ROUND(1.0 * d.pair_orders / t.n, 4)                     AS support,
    ROUND(1.0 * d.pair_orders / ia.n_orders, 4)             AS confidence,
    ROUND((1.0 * d.pair_orders / ia.n_orders)
          / (1.0 * ib.n_orders / t.n), 2)                   AS lift
FROM directed d
CROSS JOIN total t
JOIN item_orders ia ON ia.stock_code = d.code_a
JOIN item_orders ib ON ib.stock_code = d.code_b
JOIN names na       ON na.stock_code = d.code_a
JOIN names nb       ON nb.stock_code = d.code_b
WHERE 1.0 * d.pair_orders / t.n          >= 0.01
  AND 1.0 * d.pair_orders / ia.n_orders  >= 0.5;

-- (1) 분석 대상 규모와 규칙 수
SELECT COUNT(DISTINCT invoice_no)                             AS orders,
       COUNT(DISTINCT stock_code)                             AS products,
       ROUND(1.0 * COUNT(*) / COUNT(DISTINCT invoice_no), 1)  AS avg_items_per_order,
       (SELECT COUNT(*) FROM basket_rules)                    AS rules
FROM (SELECT DISTINCT invoice_no, stock_code
      FROM clean_tx
      WHERE stock_code GLOB '[0-9]*');

-- (2) 연관이 가장 강한 규칙 Top 5 (향상도순)
--     → 같은 시리즈(허브 마커 세트 등)가 거의 항상 함께 팔린다
SELECT item_a, item_b, pair_orders, support, confidence, lift
FROM basket_rules
ORDER BY lift DESC, pair_orders DESC, code_a
LIMIT 5;

-- (3) 가장 많이 함께 팔린 규칙 Top 10 (지지도순, 상품 쌍당 신뢰도가 높은 방향 1개만)
SELECT code_a, item_a, code_b, item_b, pair_orders, support, confidence, lift
FROM (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY MIN(code_a, code_b), MAX(code_a, code_b)
                              ORDER BY confidence DESC, code_a) AS rn
    FROM basket_rules
)
WHERE rn = 1
ORDER BY pair_orders DESC, lift DESC
LIMIT 10;
