"""Migrate data from PostgreSQL to MySQL.

- Creates MySQL tables (if not exists) for the 3 tables defined under db/sql/.
- Imports ALL rows from PostgreSQL into MySQL.
- Does NOT delete/overwrite existing MySQL data; uses upsert/ignore to avoid conflicts.

Usage:
    python scripts/migrate_pg_to_mysql.py

Environment variables (optional):
    PG_DSN   e.g. "dbname=game_data user=postgres password=root host=localhost port=5432"

MySQL connection is read from config.MYSQL_CONN:
    {dbname, user, password, host, port}

Notes:
- PostgreSQL array columns are stored into MySQL JSON columns.
- PostgreSQL jsonb is stored into MySQL JSON.
- Timestamps stored as DATETIME.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime
from decimal import Decimal

import config


def _json_default(obj):
    if obj is None:
        return None
    if isinstance(obj, (datetime, date)):
        return obj.isoformat(sep=" ", timespec="seconds") if isinstance(obj, datetime) else obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    return str(obj)


def _to_mysql_json(val):
    if val is None:
        return None
    # psycopg2 returns lists for arrays and dict for jsonb (if extras registered), but can be str too.
    if isinstance(val, (list, dict)):
        return json.dumps(val, ensure_ascii=False, default=_json_default)
    return json.dumps(val, ensure_ascii=False, default=_json_default)


def ensure_mysql_schema(mysql_conn):
    """Create tables/indexes in MySQL roughly equivalent to db/sql/*.sql."""
    cur = mysql_conn.cursor()

    # fm_tags
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS fm_tags (
            id INT NOT NULL,
            name VARCHAR(255) NOT NULL,
            icon TEXT,
            PRIMARY KEY (id),
            UNIQUE KEY fm_tags_name_key (name)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """
    )

    # fm_files
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS fm_files (
            id INT NOT NULL,
            path TEXT NOT NULL,
            alias VARCHAR(255) NOT NULL,
            tags VARCHAR(255),
            PRIMARY KEY (id),
            UNIQUE KEY unique_file (path(255), alias)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """
    )

    # game_assets
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS game_assets (
            id INT NOT NULL,
            title VARCHAR(255),
            file_path TEXT,
            web_url VARCHAR(1024),
            software JSON,
            file_type VARCHAR(255),
            note TEXT,
            keywords JSON,
            meta JSON,
            score DECIMAL(10,2),
            ctime DATETIME,
            file_extension JSON,
            src INT,
            price INT,
            license INT,
            pics JSON,
            pics_local JSON,
            preview VARCHAR(2048),
            PRIMARY KEY (id),
            KEY idx_ctime (ctime),
            KEY idx_file_type (file_type),
            KEY idx_title (title),
            KEY idx_web_url (web_url(255))
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
        """
    )

    mysql_conn.commit()
    cur.close()


def fetchall_pg(pg_cur, query: str):
    pg_cur.execute(query)
    cols = [d[0] for d in pg_cur.description]
    rows = pg_cur.fetchall()
    return cols, rows


def migrate_table(pg_cur, mysql_conn, table_name: str):
    mcur = mysql_conn.cursor()

    cols, rows = fetchall_pg(pg_cur, f"SELECT * FROM {table_name} ORDER BY id")
    if not rows:
        print(f"[SKIP] {table_name}: no rows")
        mcur.close()
        return

    # Build insert with ON DUPLICATE KEY UPDATE to keep existing rows as-is (no overwrite)
    placeholders = ",".join(["%s"] * len(cols))
    col_list = ",".join([f"`{c}`" for c in cols])

    # If duplicate (same PK), do nothing: update id=id
    on_dup = "`id`=`id`"

    sql_insert = (
        f"INSERT INTO `{table_name}` ({col_list}) VALUES ({placeholders}) "
        f"ON DUPLICATE KEY UPDATE {on_dup}"
    )

    def convert_row(row):
        out = []
        for c, v in zip(cols, row):
            if table_name == "game_assets" and c in {
                "software",
                "keywords",
                "file_extension",
                "pics",
                "pics_local",
                "meta",
            }:
                out.append(_to_mysql_json(v))
            else:
                # psycopg2 timestamp -> datetime ok
                if isinstance(v, Decimal):
                    out.append(v)
                else:
                    out.append(v)
        return tuple(out)

    batch = []
    batch_size = 1000
    inserted = 0

    for r in rows:
        batch.append(convert_row(r))
        if len(batch) >= batch_size:
            mcur.executemany(sql_insert, batch)
            mysql_conn.commit()
            inserted += len(batch)
            batch.clear()

    if batch:
        mcur.executemany(sql_insert, batch)
        mysql_conn.commit()
        inserted += len(batch)

    print(f"[OK] {table_name}: processed {inserted} rows")
    mcur.close()


def main():
    # Lazy imports so script still imports without deps installed
    import psycopg2

    try:
        import pymysql
    except ImportError as e:
        raise SystemExit(
            "Missing dependency 'pymysql'. Install it first: pip install pymysql"
        ) from e

    pg_dsn = os.environ.get(
        "PG_DSN",
        "dbname=game_data user=postgres password=root host=localhost port=5432",
    )

    mysql_cfg = config.MYSQL_CONN
    mysql_db = mysql_cfg.get("dbname") or mysql_cfg.get("database")
    if not mysql_db:
        raise SystemExit("config.MYSQL_CONN must contain 'dbname' (database name)")

    print("Connecting to PostgreSQL...")
    pg_conn = psycopg2.connect(pg_dsn)

    print("Connecting to MySQL...")
    mysql_conn = pymysql.connect(
        host=mysql_cfg.get("host", "localhost"),
        user=mysql_cfg.get("user", "root"),
        password=mysql_cfg.get("password", ""),
        database=mysql_db,
        port=int(mysql_cfg.get("port", 3306)),
        charset="utf8mb4",
        autocommit=False,
    )

    try:
        ensure_mysql_schema(mysql_conn)

        with pg_conn.cursor() as pg_cur:
            # Order matters if you add FKs later; currently none.
            for t in ["fm_tags", "fm_files", "game_assets"]:
                migrate_table(pg_cur, mysql_conn, t)

    finally:
        try:
            pg_conn.close()
        except Exception:
            pass
        try:
            mysql_conn.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()

