"""Logical DB backup to a timestamped .sql file (run from backend/: python scripts/backup.py [dir]).

Dumps every table except the ephemeral/security-sensitive ones (login_attempts,
refresh_tokens). Output contains password hashes — store it somewhere private,
never commit it (backups/ is gitignored).
"""
import sys
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import inspect, text  # noqa: E402
from app.database import engine  # noqa: E402

SKIP = {"login_attempts", "refresh_tokens"}


def sql_literal(v):
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, (int, float, Decimal)):
        return str(v)
    if isinstance(v, (datetime, date)):
        return "'" + v.isoformat(sep=" ") + "'"
    if isinstance(v, (bytes, bytearray)):
        return "X'" + bytes(v).hex() + "'"
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"


def main():
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "backups")
    out_dir.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = out_dir / f"sims-backup-{stamp}.sql"
    insp = inspect(engine)
    with engine.connect() as conn, open(path, "w") as f:
        f.write(f"-- BookExpert SIMS backup {stamp} (restore: mysql < file.sql)\n")
        f.write("SET FOREIGN_KEY_CHECKS=0;\n")
        for table in insp.get_table_names():
            if table in SKIP:
                continue
            cols = [c["name"] for c in insp.get_columns(table)]
            rows = conn.execute(text(f"SELECT * FROM `{table}`")).fetchall()
            f.write(f"\n-- {table}: {len(rows)} rows\n")
            for r in rows:
                vals = ", ".join(sql_literal(v) for v in r)
                f.write(f"INSERT INTO `{table}` ({', '.join('`' + c + '`' for c in cols)}) VALUES ({vals});\n")
        f.write("SET FOREIGN_KEY_CHECKS=1;\n")
    print(f"backup written: {path}")


if __name__ == "__main__":
    main()
