/* =====================================================================
   02. 매출 현황 (Sales Overview)
   ---------------------------------------------------------------------
   목적   : 월별 매출·주문·고객 추이와 매출 상위 상품을 파악한다.
   기법   : SUBSTR 날짜 함수, GROUP BY, 집계 함수, ORDER BY, LIMIT(Top N)
   학습   : SQLD 5강(함수) · 8강(GROUP BY/HAVING) · 9강(ORDER BY) · 19강(Top N)
   선행   : 01_cleaning.sql (clean_tx 뷰)
   ===================================================================== */

-- (1) 월별 매출 추이
SELECT
    SUBSTR(invoice_date, 1, 7)            AS month,
    ROUND(SUM(amount), 2)                 AS revenue,
    COUNT(DISTINCT invoice_no)            AS orders,
    COUNT(DISTINCT customer_id)           AS customers,
    ROUND(SUM(amount)
          / COUNT(DISTINCT invoice_no), 2)  AS avg_order_value
FROM clean_tx
GROUP BY SUBSTR(invoice_date, 1, 7)
ORDER BY month;

-- (2) 매출 상위 10개 상품
SELECT
    stock_code,
    MAX(description)                      AS description,
    SUM(quantity)                         AS units_sold,
    ROUND(SUM(amount), 2)                 AS revenue,
    COUNT(DISTINCT invoice_no)            AS orders
FROM clean_tx
GROUP BY stock_code
ORDER BY revenue DESC
LIMIT 10;
