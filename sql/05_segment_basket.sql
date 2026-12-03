/* =====================================================================
   05. 고객 등급 × 장바구니 (Segment-level Basket)
   ---------------------------------------------------------------------
   목적   : RFM 등급별로 "함께 사는 상품 조합"이 어떻게 다른지 본다.
            → 두 분석(03 RFM, 04 장바구니)을 하나로 연결
   기법   : 다중 조인(clean_tx ↔ rfm), 셀프 조인, GROUP BY,
            ROW_NUMBER() OVER (PARTITION BY ...) 로 등급별 Top 3
   학습   : SQLD 10~11강(표준 조인) · 18강(윈도우 함수) · 19강(Top N) · 20강(셀프 조인)
   선행   : 01_cleaning.sql (clean_tx 뷰), 03_rfm.sql (rfm 뷰)
   주의   : 등급마다 주문 수가 크게 달라(VIP 약 2,300건 vs 신규·유망 약 170건)
            조합 건수를 등급끼리 직접 비교하지 않는다. 주문이 적은 등급은 참고용.
   ===================================================================== */

-- (1) 등급별 고객 수·주문 수 (조합 건수를 해석할 때의 기준)
SELECT r.segment,
       COUNT(DISTINCT r.customer_id) AS customers,
       COUNT(DISTINCT c.invoice_no)  AS orders
FROM clean_tx c
JOIN rfm r ON r.customer_id = c.customer_id
WHERE c.stock_code GLOB '[0-9]*'
GROUP BY r.segment
ORDER BY orders DESC;

-- (2) 등급별로 가장 많이 함께 산 상품 조합 Top 3
WITH
seg_items AS (
    SELECT DISTINCT c.invoice_no, c.stock_code, r.segment
    FROM clean_tx c
    JOIN rfm r ON r.customer_id = c.customer_id
    WHERE c.stock_code GLOB '[0-9]*'
),
names AS (
    SELECT stock_code, description FROM (
        SELECT stock_code, description,
               ROW_NUMBER() OVER (PARTITION BY stock_code ORDER BY COUNT(*) DESC, description) AS rn
        FROM clean_tx
        GROUP BY stock_code, description
    ) WHERE rn = 1
),
seg_pairs AS (
    SELECT a.segment, a.stock_code AS code_a, b.stock_code AS code_b,
           COUNT(*) AS pair_orders
    FROM seg_items a
    JOIN seg_items b
      ON a.invoice_no = b.invoice_no
     AND a.stock_code < b.stock_code
    GROUP BY a.segment, a.stock_code, b.stock_code
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY segment
               ORDER BY pair_orders DESC, code_a, code_b
           ) AS rank_in_segment
    FROM seg_pairs
)
SELECT r.segment, r.rank_in_segment,
       na.description AS item_a, nb.description AS item_b, r.pair_orders
FROM ranked r
JOIN names na ON na.stock_code = r.code_a
JOIN names nb ON nb.stock_code = r.code_b
WHERE r.rank_in_segment <= 3
ORDER BY CASE r.segment WHEN 'VIP' THEN 1 WHEN '충성 고객' THEN 2 WHEN '신규·유망' THEN 3
                        WHEN '이탈 위험' THEN 4 ELSE 5 END,
         r.rank_in_segment;
