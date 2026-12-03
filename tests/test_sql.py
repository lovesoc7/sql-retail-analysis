import os
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
DB = ROOT / "data" / "retail_uk_1000.db"


@pytest.fixture(scope="module")
def con():
    from run_all import connect
    c = connect()
    yield c
    c.close()


def test_sample_shape():
    c = sqlite3.connect(DB)
    n_cust = c.execute("SELECT COUNT(DISTINCT customer_id) FROM transactions").fetchone()[0]
    n_rows = c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    assert n_cust == 1000
    assert c.execute("SELECT COUNT(*) FROM transactions WHERE customer_id IS NULL").fetchone()[0] > 0
    assert 80_000 <= n_rows <= 110_000
    assert os.path.getsize(DB) < 15 * 1024 * 1024
    # raw rows kept: there must be dirty rows to clean
    assert c.execute("SELECT COUNT(*) FROM transactions WHERE invoice_no LIKE 'C%'").fetchone()[0] > 0


def test_clean_view(con):
    q = lambda w: con.execute(f"SELECT COUNT(*) FROM clean_tx WHERE {w}").fetchone()[0]
    assert q("invoice_no LIKE 'C%'") == 0
    assert q("customer_id IS NULL") == 0
    assert q("quantity <= 0") == 0
    assert q("unit_price <= 0") == 0
    assert q("1=1") > 50_000


def test_overview(con):
    from run_all import run_sql
    monthly = run_sql(ROOT / "sql" / "02_overview.sql")[0]
    assert len(monthly) == 13
    total = con.execute("SELECT SUM(amount) FROM clean_tx").fetchone()[0]
    assert abs(monthly["revenue"].sum() - total) < 1.0


SEGMENTS = {"VIP", "충성 고객", "신규·유망", "이탈 위험", "휴면"}


def test_rfm_complete(con):
    n_cust = con.execute("SELECT COUNT(DISTINCT customer_id) FROM clean_tx").fetchone()[0]
    assert con.execute("SELECT COUNT(*) FROM rfm").fetchone()[0] == n_cust
    assert con.execute("SELECT COUNT(*) FROM rfm WHERE segment IS NULL").fetchone()[0] == 0
    segs = {r[0] for r in con.execute("SELECT DISTINCT segment FROM rfm")}
    assert segs <= SEGMENTS and len(segs) == 5
    for col in ("r_score", "f_score", "m_score"):
        lo, hi = con.execute(f"SELECT MIN({col}), MAX({col}) FROM rfm").fetchone()
        assert (lo, hi) == (1, 5)
    # customers with identical frequency must get identical f_score (no tie splitting)
    assert con.execute("SELECT COUNT(*) FROM (SELECT frequency FROM rfm GROUP BY frequency "
                       "HAVING COUNT(DISTINCT f_score) > 1)").fetchone()[0] == 0


def test_segment_summary(con):
    from run_all import run_sql
    summary = run_sql(ROOT / "sql" / "03_rfm.sql")[-1]
    assert set(summary["segment"]) == SEGMENTS
    assert abs(summary["revenue_share_pct"].sum() - 100) <= 0.3  # 1-decimal rounding


def test_basket_rules(con):
    import pandas as pd
    from run_all import run_sql
    rules = run_sql(ROOT / "sql" / "04_basket.sql")[-1]
    assert len(rules) >= 10
    assert (rules["support"] >= 0.01).all() and (rules["confidence"] >= 0.5).all()
    assert rules["pair_orders"].is_monotonic_decreasing
    strongest = run_sql(ROOT / "sql" / "04_basket.sql")[1]
    assert strongest["lift"].is_monotonic_decreasing and len(strongest) == 5
    # independent recomputation in pandas
    tx = pd.read_sql("SELECT DISTINCT invoice_no, stock_code FROM clean_tx WHERE stock_code GLOB '[0-9]*'", con)
    n = tx["invoice_no"].nunique()
    item = tx.groupby("stock_code").size()
    sets = tx.groupby("invoice_no")["stock_code"].apply(set)
    for r in rules.head(5).itertuples():
        both = sum(1 for s in sets if r.code_a in s and r.code_b in s)
        assert both == r.pair_orders
        conf = both / item[r.code_a]
        lift = conf / (item[r.code_b] / n)
        assert abs(r.support - both / n) <= 5e-5  # ROUND(,4)
        assert abs(r.confidence - conf) <= 5e-5
        assert abs(r.lift - lift) <= 5e-3  # ROUND(,2)
    # one name per product
    assert not rules.duplicated(["code_a", "code_b"]).any()


def test_segment_basket(con):
    from run_all import run_sql
    seg = run_sql(ROOT / "sql" / "05_segment_basket.sql")[-1]
    assert {"segment", "item_a", "item_b", "pair_orders"} <= set(seg.columns)
    assert (seg["segment"] == "VIP").sum() >= 1


FIGURES = ["flow", "schema", "monthly_sales", "rfm_segments", "basket_top_rules",
           "card_01_cleaning", "card_02_overview", "card_03_rfm", "card_04_basket",
           "card_05_segment_basket"]


def test_figures():
    from PIL import Image
    for name in FIGURES:
        p = ROOT / "results" / "figures" / f"{name}.png"
        assert p.exists(), name
        assert Image.open(p).size == (1920, 1080), name


def test_card_excerpts_match_sql():
    from make_figures import EXCERPTS
    for name, code in EXCERPTS.items():
        sql_lines = {" ".join(l.split()) for l in
                     (ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8").splitlines()}
        for line in code.strip("\n").splitlines():
            if line.strip() in ("", "…") or line.strip().startswith("--"):
                continue
            assert " ".join(line.split()) in sql_lines, f"{name}: {line!r}"


def test_basket_scale_reports_rules_and_distinct_items(con):
    from run_all import run_sql
    scale = run_sql(ROOT / "sql" / "04_basket.sql")[0]
    n_rules = con.execute("SELECT COUNT(*) FROM basket_rules").fetchone()[0]
    assert scale.loc[0, "rules"] == n_rules
    orders, items = con.execute("SELECT COUNT(DISTINCT invoice_no), COUNT(*) FROM (SELECT DISTINCT "
                                "invoice_no, stock_code FROM clean_tx WHERE stock_code GLOB '[0-9]*')").fetchone()
    assert abs(scale.loc[0, "avg_items_per_order"] - round(items / orders, 1)) < 1e-9


def test_segment_order_counts(con):
    from run_all import run_sql
    counts = run_sql(ROOT / "sql" / "05_segment_basket.sql")[0]
    assert set(counts.columns) >= {"segment", "customers", "orders"}
    assert counts["orders"].sum() == con.execute("SELECT COUNT(DISTINCT invoice_no) FROM clean_tx "
                                                 "WHERE stock_code GLOB '[0-9]*'").fetchone()[0]


def test_readme_numbers_match_results():
    import pandas as pd
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    scale = pd.read_csv(ROOT / "results" / "04_basket_1.csv")
    assert f"규칙 {int(scale.loc[0, 'rules'])}개" in readme
    assert "81~98%" not in readme and "상반기의 약 2배" not in readme
