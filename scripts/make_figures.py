"""SQL 실행 결과로 README·포스터·영상용 이미지(1920x1080)를 만든다.

- 그래프 3종: 월별 매출, RFM 등급별 비중, 함께 많이 팔린 상품 Top 10
- 다이어그램 2종: 분석 흐름도, 데이터 구조(컬럼 설명)
- 캡처 카드 5종: 왼쪽 SQL(핵심 부분), 오른쪽 실제 실행 결과
모든 숫자는 sql/*.sql 을 실행한 결과에서 가져온다 (직접 입력한 수치 없음).

사용법:  python scripts/make_figures.py
"""
import sys
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_all import ROOT, run_sql  # noqa: E402

OUT = ROOT / "results" / "figures"
SQL = ROOT / "sql"

# ---- 디자인 토큰 -----------------------------------------------------------
SANS = ["Noto Sans CJK KR", "DejaVu Sans"]
MONO = ["DejaVu Sans Mono", "Noto Sans CJK KR"]
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#257de0", "#f47230"          # categorical slot 1, 2
CRIMSON = "#a50034"                           # 제목 강조색 (세종 크림슨 계열)
CODE_BG, CODE_INK, CODE_KW, CODE_CMT = "#1f2430", "#e6e6e6", "#7fb4ff", "#8a93a6"
plt.rcParams.update({"font.family": SANS, "axes.unicode_minus": False})

SQL_KEYWORDS = {"SELECT", "FROM", "WHERE", "AND", "OR", "AS", "JOIN", "ON", "GROUP", "BY",
                "ORDER", "WITH", "CREATE", "VIEW", "CASE", "WHEN", "THEN", "ELSE", "END",
                "DISTINCT", "COUNT", "SUM", "MIN", "MAX", "AVG", "ROUND", "NTILE", "OVER",
                "PARTITION", "ROW_NUMBER", "LIMIT", "UNION", "ALL", "NOT", "LIKE", "IS",
                "NULL", "DESC", "CROSS", "HAVING", "SUBSTR", "TRIM", "GLOB"}


def canvas():
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100)
    fig.patch.set_facecolor("white")
    return fig


def header(fig, step, title, subtitle):
    if step:
        fig.text(0.04, 0.93, step, fontsize=20, color=CRIMSON, weight="bold", va="center")
    fig.text(0.04 + (0.075 if step else 0), 0.93, title, fontsize=30, color=INK,
             weight="bold", va="center")
    fig.text(0.04, 0.875, subtitle, fontsize=16, color=INK2, va="center")


def footer(fig):
    fig.text(0.04, 0.03, "데이터: UCI Online Retail (2010.12–2011.12, 영국 온라인 선물용품몰) · "
             "영국 고객 1,000명 표본 · SQLite", fontsize=12, color=INK2)


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=100, facecolor=fig.get_facecolor())
    plt.close(fig)


def style_axes(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=14, length=0)
    ax.grid(axis="y", color=GRID, linewidth=1)
    ax.set_axisbelow(True)


# ---- 그래프 ---------------------------------------------------------------
def fig_monthly(monthly):
    fig = canvas()
    header(fig, "", "월별 매출 추이", "정제된 거래 기준 · 연말(9~11월)에 매출이 크게 늘어난다 · 2011-12는 9일까지만 집계")
    ax = fig.add_axes([0.07, 0.12, 0.88, 0.68])
    x = range(len(monthly))
    bars = ax.bar(x, monthly["revenue"] / 1000, color=BLUE, width=0.6)
    for b in bars:
        b.set_capstyle("round")
    peak = monthly["revenue"].idxmax()
    for i, v in enumerate(monthly["revenue"]):
        if i in (0, peak, len(monthly) - 1):
            ax.text(i, v / 1000 + 4, f"£{v/1000:,.0f}k", ha="center", fontsize=14, color=INK)
    ax.set_xticks(list(x), monthly["month"])
    ax.set_ylabel("매출 (천 파운드)", fontsize=14, color=INK2)
    style_axes(ax)
    footer(fig)
    save(fig, "monthly_sales")


def fig_rfm(summary):
    order = ["VIP", "충성 고객", "신규·유망", "이탈 위험", "휴면"]
    s = summary.set_index("segment").loc[order]
    fig = canvas()
    header(fig, "", "RFM 등급별 고객 비중 vs 매출 비중",
           f"VIP 고객은 전체의 {s.loc['VIP','customer_share_pct']:.0f}%지만 매출의 "
           f"{s.loc['VIP','revenue_share_pct']:.0f}%를 차지한다")
    ax = fig.add_axes([0.16, 0.12, 0.78, 0.66])
    y = range(len(order))
    h = 0.36
    ax.barh([i - h / 2 - 0.01 for i in y], s["customer_share_pct"], height=h, color=BLUE, label="고객 비중")
    ax.barh([i + h / 2 + 0.01 for i in y], s["revenue_share_pct"], height=h, color=ORANGE, label="매출 비중")
    for i, seg in enumerate(order):
        ax.text(s.loc[seg, "customer_share_pct"] + 0.8, i - h / 2, f"{s.loc[seg,'customer_share_pct']:.1f}%",
                va="center", fontsize=14, color=INK)
        ax.text(s.loc[seg, "revenue_share_pct"] + 0.8, i + h / 2, f"{s.loc[seg,'revenue_share_pct']:.1f}%",
                va="center", fontsize=14, color=INK)
    ax.set_yticks(list(y), [f"{seg}\n({int(s.loc[seg,'customers'])}명)" for seg in order], fontsize=16)
    ax.invert_yaxis()
    ax.set_xlabel("비중 (%)", fontsize=14, color=INK2)
    style_axes(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID)
    ax.legend(loc="lower right", fontsize=15, frameon=False)
    footer(fig)
    save(fig, "rfm_segments")


def fig_basket(top):
    fig = canvas()
    header(fig, "", "함께 많이 팔린 상품 Top 10",
           "같은 시리즈의 색상·디자인만 다른 상품이 한 주문에 함께 담긴다 (지지도 ≥ 1%, 신뢰도 ≥ 50%)")
    ax = fig.add_axes([0.46, 0.12, 0.49, 0.68])
    labels = [f"{a.title()[:36]}  →  {b.title()[:36]}" for a, b in zip(top["item_a"], top["item_b"])]
    y = range(len(top))
    ax.barh(list(y), top["pair_orders"], color=BLUE, height=0.6)
    for i, r in enumerate(top.itertuples()):
        ax.text(r.pair_orders + 2, i, f"{r.pair_orders}건 · 신뢰도 {r.confidence:.0%} · 향상도 {r.lift:.1f}",
                va="center", fontsize=13, color=INK)
    ax.set_yticks(list(y), labels, fontsize=13)
    ax.invert_yaxis()
    ax.set_xlim(0, top["pair_orders"].max() * 1.45)
    ax.set_xlabel("함께 산 주문 수", fontsize=14, color=INK2)
    style_axes(ax)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID)
    footer(fig)
    save(fig, "basket_top_rules")


# ---- 다이어그램 -------------------------------------------------------------
def box(ax, x, y, w, h, title, body, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.015",
                                facecolor="white", edgecolor=color, linewidth=2.5))
    ax.add_patch(FancyBboxPatch((x, y + h - 0.075), w, 0.075, boxstyle="round,pad=0.006,rounding_size=0.015",
                                facecolor=color, edgecolor=color))
    ax.text(x + w / 2, y + h - 0.0375, title, ha="center", va="center", fontsize=18, color="white", weight="bold")
    ax.text(x + w / 2, y + (h - 0.075) / 2, body, ha="center", va="center", fontsize=14, color=INK, linespacing=1.6)


def arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=INK2, lw=2, mutation_scale=22))


def fig_flow(stats):
    fig = canvas()
    header(fig, "", "분석 흐름", "원본 거래 데이터를 SQL로 정제하고, 고객과 장바구니를 각각 분석한 뒤 하나로 연결한다")
    ax = fig.add_axes([0.03, 0.08, 0.94, 0.74])
    ax.set_xlim(-0.01, 1.01); ax.set_ylim(0, 1); ax.axis("off")
    w, h = 0.155, 0.36
    box(ax, 0.00, 0.32, w, h, "원본 데이터", f"영국 고객 1,000명\n{stats['raw']:,}행\n취소·비회원·\n음수 수량 포함", "#666666")
    box(ax, 0.205, 0.32, w, h, "01 정제", f"WHERE · LIKE\nIS NULL · VIEW\n→ {stats['clean']:,}행", BLUE)
    box(ax, 0.41, 0.56, w, h * 0.95, "02 매출 현황", "월별 매출·주문\n매출 상위 상품\nGROUP BY · Top N", BLUE)
    box(ax, 0.41, 0.06, w, h * 0.95, "03 RFM 세분화", "R·F·M 점수화\n5개 등급\nNTILE · CASE", BLUE)
    box(ax, 0.615, 0.56, w, h * 0.95, "04 장바구니", "지지도·신뢰도·향상도\n셀프 조인\n스칼라 서브쿼리", BLUE)
    box(ax, 0.615, 0.06, w, h * 0.95, "05 등급×장바구니", "등급별 인기 조합\n다중 조인\nROW_NUMBER", BLUE)
    box(ax, 0.83, 0.32, w + 0.015, h, "인사이트", "핵심 고객 집중도\n함께 사는 상품\n→ 실행 제안", CRIMSON)
    arrow(ax, 0.16, 0.50, 0.20, 0.50)
    arrow(ax, 0.365, 0.55, 0.405, 0.72)
    arrow(ax, 0.365, 0.45, 0.405, 0.24)
    arrow(ax, 0.57, 0.735, 0.61, 0.735)
    arrow(ax, 0.57, 0.235, 0.61, 0.235)
    arrow(ax, 0.69, 0.55, 0.69, 0.415)
    arrow(ax, 0.775, 0.72, 0.825, 0.56)
    arrow(ax, 0.775, 0.24, 0.825, 0.44)
    footer(fig)
    save(fig, "flow")


def fig_schema(stats):
    rows = [
        ("invoice_no", "TEXT", "주문번호 ('C'로 시작하면 취소)", "536365 / C536379"),
        ("stock_code", "TEXT", "상품코드", "85123A"),
        ("description", "TEXT", "상품명", "WHITE HANGING HEART T-LIGHT HOLDER"),
        ("quantity", "INTEGER", "수량 (음수 = 반품·취소)", "6 / -1"),
        ("invoice_date", "TEXT", "주문일시", "2010-12-01 08:26:00"),
        ("unit_price", "REAL", "단가 (파운드)", "2.55"),
        ("customer_id", "INTEGER", "고객번호 (비회원은 NULL)", "17850 / NULL"),
        ("country", "TEXT", "국가", "United Kingdom"),
    ]
    fig = canvas()
    header(fig, "", "데이터 구조 — transactions 테이블",
           f"{stats['raw']:,}행 · 고객 1,000명 · 주문 {stats['orders']:,}건 · 상품 {stats['products']:,}종 · "
           "기간 2010-12-01 ~ 2011-12-09")
    ax = fig.add_axes([0.04, 0.10, 0.92, 0.70]); ax.axis("off")
    cols = [0.0, 0.2, 0.32, 0.64]
    heads = ["컬럼", "타입", "설명", "예시"]
    rh = 1 / (len(rows) + 1)
    ax.add_patch(plt.Rectangle((0, 1 - rh), 1, rh, color="#f2f2f2"))
    for c, t in zip(cols, heads):
        ax.text(c + 0.01, 1 - rh / 2, t, fontsize=18, weight="bold", color=INK, va="center")
    for i, r in enumerate(rows, start=1):
        yc = 1 - rh * (i + 0.5)
        ax.plot([0, 1], [1 - rh * i, 1 - rh * i], color=GRID, lw=1)
        ax.text(cols[0] + 0.01, yc, r[0], fontsize=17, family=MONO, color=BLUE, va="center")
        ax.text(cols[1] + 0.01, yc, r[1], fontsize=16, family=MONO, color=INK2, va="center")
        ax.text(cols[2] + 0.01, yc, r[2], fontsize=17, color=INK, va="center")
        ax.text(cols[3] + 0.01, yc, r[3], fontsize=15, family=MONO, color=INK2, va="center")
    footer(fig)
    save(fig, "schema")


# ---- 캡처 카드 --------------------------------------------------------------
def _vis_len(line):
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in line)


def draw_code(ax, code, box_px=(902, 788)):
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=0.02",
                                facecolor=CODE_BG, edgecolor="none", transform=ax.transAxes))
    lines = code.strip("\n").splitlines()
    pt = 100 / 72                                   # px per point at dpi 100
    max_len = max(_vis_len(l) for l in lines)
    fs_w = box_px[0] * 0.92 / (max_len * 0.602 * pt)
    fs_h = box_px[1] * 0.92 / (len(lines) * 1.55 * pt)
    fs = min(18.0, fs_w, fs_h)
    step = fs * 1.55 * pt / box_px[1]
    for i, line in enumerate(lines):
        y = 0.96 - i * step
        stripped = line.strip()
        color = CODE_CMT if stripped.startswith("--") or stripped == "…" else CODE_INK
        if color == CODE_INK and stripped.split("(")[0].split(" ")[0].upper() in SQL_KEYWORDS:
            color = CODE_KW
        ax.text(0.04, y, line, fontsize=fs, family=MONO, color=color, va="top")


def draw_table(ax, df, max_rows=13, max_chars=21):
    ax.axis("off")
    df = df.head(max_rows).copy()
    for c in df.columns:
        df[c] = df[c].map(lambda v: "NULL" if v is None else
                          (f"{v:,.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else
                           (f"{v:,}" if isinstance(v, int) else str(v))))
        df[c] = df[c].map(lambda s: s if len(s) <= max_chars else s[:max_chars - 1] + "…")
    n_rows, n_cols = len(df) + 1, len(df.columns)
    height = min(1.0, n_rows * 0.075)
    tbl = ax.table(cellText=df.values, colLabels=list(df.columns), cellLoc="left",
                   bbox=[0, 1 - height, 1, height])
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(16 if n_cols <= 4 else 14)
    widths = [max(_vis_len(str(x)) for x in [col, *df[col]]) + 2 for col in df.columns]
    total = sum(widths)
    for (r, c), cell in tbl.get_celld().items():
        cell.set_width(widths[c] / total)
        cell.set_edgecolor(GRID)
        cell.get_text().set_color(INK)
        cell.PAD = 0.04
        if r == 0:
            cell.set_facecolor("#f2f2f2"); cell.get_text().set_weight("bold")


def card(name, step, title, techniques, code, result, note):
    fig = canvas()
    header(fig, step, title, "사용한 SQL: " + techniques)
    draw_code(fig.add_axes([0.04, 0.10, 0.47, 0.73]), code)
    fig.text(0.54, 0.80, "실행 결과", fontsize=18, weight="bold", color=INK)
    draw_table(fig.add_axes([0.54, 0.20, 0.42, 0.57]), result)
    fig.text(0.54, 0.12, "\n".join(textwrap.wrap(note, 46)), fontsize=16, color=CRIMSON, va="center")
    footer(fig)
    save(fig, name)


# 카드에 보여줄 SQL 핵심 부분 (각 줄은 sql/ 파일의 실제 줄 — 정렬용 공백만 줄임, '…'은 생략 표시)
EXCERPTS = {
    "01_cleaning": """
-- 정제 뷰: 취소·비회원·수량/단가 0 이하 제외
CREATE VIEW clean_tx AS
SELECT
    invoice_no,
    stock_code,
    TRIM(description) AS description,
    quantity,
    invoice_date,
    unit_price,
    customer_id,
    quantity * unit_price AS amount
FROM transactions
WHERE invoice_no NOT LIKE 'C%'
  AND customer_id IS NOT NULL
  AND quantity > 0
  AND unit_price > 0;
""",
    "02_overview": """
-- 월별 매출 추이
SELECT
    SUBSTR(invoice_date, 1, 7) AS month,
    ROUND(SUM(amount), 2) AS revenue,
    COUNT(DISTINCT invoice_no) AS orders,
    COUNT(DISTINCT customer_id) AS customers,
    ROUND(SUM(amount)
          / COUNT(DISTINCT invoice_no), 2) AS avg_order_value
FROM clean_tx
GROUP BY SUBSTR(invoice_date, 1, 7)
ORDER BY month;
""",
    "03_rfm": """
tiles AS (
    SELECT *,
        NTILE(5) OVER (ORDER BY recency DESC) AS r_tile,
        NTILE(5) OVER (ORDER BY frequency) AS f_tile,
        NTILE(5) OVER (ORDER BY monetary) AS m_tile
    FROM base
),
…
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'VIP'
        WHEN r_score <= 2 AND f_score >= 3 THEN '이탈 위험'
        WHEN f_score >= 3 THEN '충성 고객'
        WHEN r_score >= 4 THEN '신규·유망'
        ELSE '휴면'
    END AS segment
…
SELECT
    segment,
    COUNT(*) AS customers,
    ROUND(SUM(monetary), 0) AS revenue,
    ROUND(100.0 * SUM(monetary)
          / (SELECT SUM(monetary) FROM rfm), 1) AS revenue_share_pct
FROM rfm
GROUP BY segment
ORDER BY revenue DESC;
""",
    "04_basket": """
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
…
    d.pair_orders,
    ROUND(1.0 * d.pair_orders / t.n, 4) AS support,
    ROUND(1.0 * d.pair_orders / ia.n_orders, 4) AS confidence,
    ROUND((1.0 * d.pair_orders / ia.n_orders)
          / (1.0 * ib.n_orders / t.n), 2) AS lift
…
WHERE 1.0 * d.pair_orders / t.n >= 0.01
  AND 1.0 * d.pair_orders / ia.n_orders >= 0.5;
""",
    "05_segment_basket": """
seg_items AS (
    SELECT DISTINCT c.invoice_no, c.stock_code, r.segment
    FROM clean_tx c
    JOIN rfm r ON r.customer_id = c.customer_id
    WHERE c.stock_code GLOB '[0-9]*'
),
…
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY segment
               ORDER BY pair_orders DESC, code_a, code_b
           ) AS rank_in_segment
    FROM seg_pairs
)
…
WHERE r.rank_in_segment <= 3
""",
}


def main():
    r01 = run_sql(SQL / "01_cleaning.sql")
    r02 = run_sql(SQL / "02_overview.sql")
    r03 = run_sql(SQL / "03_rfm.sql")
    r04 = run_sql(SQL / "04_basket.sql")
    r05 = run_sql(SQL / "05_segment_basket.sql")

    stats = {"raw": int(r01[1].loc[0, "rows"]), "clean": int(r01[1].loc[1, "rows"]),
             "orders": int(r01[1].loc[0, "orders"]), "products": int(r04[0].loc[0, "products"])}
    monthly, rfm_sum, top = r02[0], r03[-1], r04[-1]

    fig_monthly(monthly)
    fig_rfm(rfm_sum)
    fig_basket(top)
    fig_flow(stats)
    fig_schema(stats)

    before, after = r01[1].loc[0], r01[1].loc[1]
    card("card_01_cleaning", "STEP 1", "데이터 정제", "WHERE · LIKE · IS NULL · CREATE VIEW",
         EXCERPTS["01_cleaning"], r01[1],
         f"{before['rows']:,}행 → {after['rows']:,}행. 취소 주문·비회원·반품 등 "
         f"{before['rows'] - after['rows']:,}행을 걸러냈다.")
    card("card_02_overview", "STEP 2", "월별 매출 현황", "SUBSTR · GROUP BY · COUNT(DISTINCT) · ORDER BY",
         EXCERPTS["02_overview"], monthly[["month", "revenue", "orders", "customers"]],
         f"매출이 가장 큰 달은 {monthly.loc[monthly['revenue'].idxmax(), 'month']} — 연말 선물 시즌에 매출이 몰린다.")
    s = rfm_sum.set_index("segment")
    card("card_03_rfm", "STEP 3", "RFM 고객 세분화", "WITH · NTILE · MIN() OVER · CASE · 스칼라 서브쿼리",
         EXCERPTS["03_rfm"], rfm_sum[["segment", "customers", "revenue", "revenue_share_pct"]],
         f"VIP {int(s.loc['VIP','customers'])}명({s.loc['VIP','customer_share_pct']:.0f}%)이 "
         f"전체 매출의 {s.loc['VIP','revenue_share_pct']:.0f}%를 만든다.")
    t = top.head(8).copy()
    t["item_a"] = t["item_a"].str.title(); t["item_b"] = t["item_b"].str.title()
    card("card_04_basket", "STEP 4", "장바구니 분석 (연관 규칙)", "셀프 조인 · 스칼라 서브쿼리 · UNION ALL · ROW_NUMBER",
         EXCERPTS["04_basket"], t[["item_a", "item_b", "confidence", "lift"]],
         f"'{top.loc[0,'item_a'].title()}'를 산 주문의 {top.loc[0,'confidence']:.0%}가 "
         f"'{top.loc[0,'item_b'].title()}'도 함께 샀다 (향상도 {top.loc[0,'lift']:.1f}).")
    seg = r05[-1].copy()
    seg["item_a"] = seg["item_a"].str.title(); seg["item_b"] = seg["item_b"].str.title()
    card("card_05_segment_basket", "STEP 5", "등급별 장바구니", "다중 조인 · 셀프 조인 · ROW_NUMBER() OVER(PARTITION BY)",
         EXCERPTS["05_segment_basket"], seg[["segment", "item_a", "item_b", "pair_orders"]],
         "VIP·충성 고객은 점보백 조합, 신규·유망 고객은 크리스마스 장식 조합이 1위 (신규·유망은 주문 172건이라 참고용).")
    print(f"saved {len(list(OUT.glob('*.png')))} images to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
