/* =====================================================================
   03. RFM 고객 세분화 (Customer Segmentation)
   ---------------------------------------------------------------------
   목적   : 고객을 최근성(Recency)·빈도(Frequency)·금액(Monetary)으로
            점수화하고 5개 등급으로 나눠, 등급별 매출 기여도를 본다.
   기법   : WITH(CTE), GROUP BY, 날짜 함수(JULIANDAY),
            윈도우 함수 NTILE / MIN() OVER(PARTITION BY), CASE, 스칼라 서브쿼리
   학습   : SQLD 8강(GROUP BY) · 12~15강(서브쿼리) · 17강(그룹 함수) · 18강(윈도우 함수)
            ADsP 3과목(군집 분석 - 고객 세분화 개념)
   선행   : 01_cleaning.sql (clean_tx 뷰)

   점수 규칙 : 1~5점, 높을수록 좋음 (R은 최근일수록 높음)
               NTILE(5)로 5등분한 뒤, 같은 값을 가진 고객은 같은 점수를 받도록
               MIN() OVER (PARTITION BY 값) 으로 보정한다 (동점이면 낮은 점수 쪽).
   등급 규칙 : VIP       R≥4, F≥4, M≥4   — 최근에 자주, 많이 사는 핵심 고객
               이탈 위험 R≤2, F≥3         — 예전엔 자주 샀지만 최근 발길이 끊김
               충성 고객 F≥3              — 꾸준히 재구매하는 고객
               신규·유망 R≥4              — 최근 구매했지만 아직 구매 횟수가 적음
               휴면      그 외            — 오래전에 몇 번 사고 끊긴 고객
   ===================================================================== */

-- (1) 고객별 RFM 값 → 점수 → 등급
DROP VIEW IF EXISTS rfm;
CREATE VIEW rfm AS
WITH base AS (
    SELECT
        customer_id,
        CAST(JULIANDAY((SELECT DATE(MAX(invoice_date), '+1 day') FROM clean_tx))
             - JULIANDAY(DATE(MAX(invoice_date))) AS INTEGER)   AS recency,
        COUNT(DISTINCT invoice_no)                             AS frequency,
        ROUND(SUM(amount), 2)                                  AS monetary
    FROM clean_tx
    GROUP BY customer_id
),
tiles AS (
    SELECT *,
        -- R은 최근일수록(경과일이 작을수록) 큰 값이 되도록 DESC 정렬
        NTILE(5) OVER (ORDER BY recency DESC)  AS r_tile,
        NTILE(5) OVER (ORDER BY frequency)     AS f_tile,
        NTILE(5) OVER (ORDER BY monetary)      AS m_tile
    FROM base
),
scores AS (
    SELECT customer_id, recency, frequency, monetary,
        MIN(r_tile) OVER (PARTITION BY recency)   AS r_score,
        MIN(f_tile) OVER (PARTITION BY frequency) AS f_score,
        MIN(m_tile) OVER (PARTITION BY monetary)  AS m_score
    FROM tiles
)
SELECT *,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'VIP'
        WHEN r_score <= 2 AND f_score >= 3                   THEN '이탈 위험'
        WHEN f_score >= 3                                    THEN '충성 고객'
        WHEN r_score >= 4                                    THEN '신규·유망'
        ELSE '휴면'
    END AS segment
FROM scores;

-- (2) 고객 RFM 예시 (금액 상위 10명)
SELECT customer_id, recency, frequency, monetary, r_score, f_score, m_score, segment
FROM rfm
ORDER BY monetary DESC
LIMIT 10;

-- (3) 등급별 요약: 고객 수, 평균 R·F·M, 매출 비중
SELECT
    segment,
    COUNT(*)                                                     AS customers,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM rfm), 1)      AS customer_share_pct,
    ROUND(AVG(recency), 0)                                       AS avg_recency_days,
    ROUND(AVG(frequency), 1)                                     AS avg_frequency,
    ROUND(AVG(monetary), 0)                                      AS avg_monetary,
    ROUND(SUM(monetary), 0)                                      AS revenue,
    ROUND(100.0 * SUM(monetary)
          / (SELECT SUM(monetary) FROM rfm), 1)                 AS revenue_share_pct
FROM rfm
GROUP BY segment
ORDER BY revenue DESC;
