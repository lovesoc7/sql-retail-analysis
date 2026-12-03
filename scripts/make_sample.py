"""원본 UCI Online Retail 데이터에서 분석용 표본 DB를 만든다.

원본: UCI Machine Learning Repository - Online Retail (Chen, 2015, CC BY 4.0)
      R 패키지 `onlineretail`(github.com/allanvc/onlineretail)에 포함된 사본을 사용한다.

표본 규칙 (고정 시드 42 → 누가 실행해도 같은 결과)
  1) 영국(United Kingdom) 거래만 사용
  2) 고객번호가 있는 고객 중 1,000명을 무작위 추출 → 그 고객의 모든 원본 행(취소·반품 포함)
  3) 고객번호가 없는 비회원 주문도 5%를 함께 넣어, 원본처럼 '정제가 필요한' 상태를 유지

사용법:  python scripts/make_sample.py
"""
import sqlite3
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pyreadr

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "retail_uk_1000.db"
SEED = 42
N_CUSTOMERS = 1000
GUEST_INVOICE_SHARE = 0.05


def load_raw() -> pd.DataFrame:
    rda = RAW_DIR / "onlineretail" / "data" / "onlineretail.rda"
    if not rda.exists():
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--depth", "1",
                        "https://github.com/allanvc/onlineretail.git",
                        str(RAW_DIR / "onlineretail")], check=True)
    return next(iter(pyreadr.read_r(str(rda)).values()))


def make_sample(raw: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    uk = raw[raw["Country"] == "United Kingdom"]
    customers = np.sort(uk["CustomerID"].dropna().unique())
    picked = rng.choice(customers, N_CUSTOMERS, replace=False)
    members = uk[uk["CustomerID"].isin(picked)]

    guest = uk[uk["CustomerID"].isna()]
    guest_invoices = np.sort(guest["InvoiceNo"].unique())
    n_guest = int(len(guest_invoices) * GUEST_INVOICE_SHARE)
    guest = guest[guest["InvoiceNo"].isin(rng.choice(guest_invoices, n_guest, replace=False))]

    out = pd.concat([members, guest]).sort_values(["InvoiceDate", "InvoiceNo"])
    return pd.DataFrame({
        "invoice_no": out["InvoiceNo"].astype(str),
        "stock_code": out["StockCode"].astype(str),
        "description": out["Description"],
        "quantity": out["Quantity"].astype(int),
        "invoice_date": pd.to_datetime(out["InvoiceDate"]).dt.strftime("%Y-%m-%d %H:%M:%S"),
        "unit_price": out["UnitPrice"].round(2),
        "customer_id": out["CustomerID"].astype("Int64"),
        "country": out["Country"],
    })


def write_db(df: pd.DataFrame) -> None:
    DB_PATH.unlink(missing_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute("""
        CREATE TABLE transactions (
            invoice_no   TEXT,     -- 주문번호 ('C'로 시작하면 취소)
            stock_code   TEXT,     -- 상품코드
            description  TEXT,     -- 상품명
            quantity     INTEGER,  -- 수량 (음수 = 반품/취소)
            invoice_date TEXT,     -- 주문일시 'YYYY-MM-DD HH:MM:SS'
            unit_price   REAL,     -- 단가 (파운드)
            customer_id  INTEGER,  -- 고객번호 (비회원은 NULL)
            country      TEXT      -- 국가
        )""")
    con.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?,?,?)",
                    df.astype(object).where(df.notna(), None).itertuples(index=False))
    con.commit()
    con.execute("VACUUM")
    con.close()


if __name__ == "__main__":
    sample = make_sample(load_raw())
    write_db(sample)
    print(f"{DB_PATH.name}: {len(sample):,} rows, "
          f"{sample['customer_id'].nunique()} customers, {DB_PATH.stat().st_size/1e6:.1f} MB")
