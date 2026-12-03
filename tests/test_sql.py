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
