"""sql/ 폴더의 SQL 파일을 순서대로 실행하고, 각 SELECT 결과를 results/*.csv로 저장한다.

SQL 파일은 sqliteonline.com 에서도 그대로 실행되는 순수 SQLite 문법이다.
사용법:  python scripts/run_all.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "retail_uk_1000.db"
SQL_DIR = ROOT / "sql"
RESULTS = ROOT / "results"

_con = None


def split_statements(sql: str) -> list[str]:
    """세미콜론 기준으로 완전한 문장 단위로 나눈다 (주석 안의 ; 는 고려하지 않음)."""
    parts, buf = [], ""
    for line in sql.splitlines(keepends=True):
        buf += line
        if sqlite3.complete_statement(buf):
            parts.append(buf.strip())
            buf = ""
    return [p for p in parts if p.strip().strip(";").strip()]


def connect() -> sqlite3.Connection:
    """원본 DB를 메모리로 복사하고 모든 SQL을 실행해 뷰가 준비된 연결을 반환한다."""
    global _con
    if _con is None:
        disk = sqlite3.connect(DB_PATH)
        _con = sqlite3.connect(":memory:")
        disk.backup(_con)
        disk.close()
        for f in sorted(SQL_DIR.glob("*.sql")):
            _run(f, _con)
    return _con


def _run(path: Path, con: sqlite3.Connection) -> list[pd.DataFrame]:
    frames = []
    for stmt in split_statements(path.read_text(encoding="utf-8")):
        cur = con.execute(stmt)
        if cur.description:
            frames.append(pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description]))
    con.commit()
    return frames


def run_sql(path) -> list[pd.DataFrame]:
    """SQL 파일 하나를 실행해 SELECT 결과 목록을 반환한다."""
    return _run(Path(path), connect())


if __name__ == "__main__":
    RESULTS.mkdir(exist_ok=True)
    for f in sorted(SQL_DIR.glob("*.sql")):
        for i, df in enumerate(run_sql(f), 1):
            out = RESULTS / f"{f.stem}_{i}.csv"
            df.to_csv(out, index=False, encoding="utf-8-sig")
            print(f"{out.relative_to(ROOT)}  ({len(df)} rows)")
