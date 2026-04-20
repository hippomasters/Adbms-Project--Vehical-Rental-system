import psycopg2
import psycopg2.extras
import streamlit as st
import pandas as pd

# ── Connection config ────────────────────────────────────────────────────────
# Edit these to match your PostgreSQL setup
DB_CONFIG = {
    "host":     "localhost",
    "port":     5432,
    "dbname":   "vehical_rental_db",
    "user":     "postgres",
    "password": "asdf567",   # change to your password
}

@st.cache_resource
def get_connection():
    """Return a persistent psycopg2 connection (cached per session)."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = False
        return conn
    except psycopg2.OperationalError as e:
        return None

def run_query(sql: str, params=None) -> pd.DataFrame:
    """Execute a SELECT and return a DataFrame."""
    conn = get_connection()
    if conn is None:
        return pd.DataFrame()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            return pd.DataFrame([dict(r) for r in rows])
    except Exception as e:
        conn.rollback()
        st.error(f"Query error: {e}")
        return pd.DataFrame()

def run_proc(sql: str, params=None) -> tuple[bool, str]:
    """Execute INSERT/UPDATE/DELETE/CALL. Returns (success, message)."""
    conn = get_connection()
    if conn is None:
        return False, "No database connection."
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            notices = conn.notices[:]
            conn.notices.clear()
            conn.commit()
            msg = "\n".join(notices) if notices else "Done."
            return True, msg
    except psycopg2.Error as e:
        conn.rollback()
        return False, str(e.pglookuperror if hasattr(e, 'pglookuperror') else e).strip()
    except Exception as e:
        conn.rollback()
        return False, str(e)

def call_proc(name: str, args: list) -> tuple[bool, str]:
    """Convenience wrapper for CALL stored_proc(...)."""
    placeholders = ", ".join(["%s"] * len(args))
    sql = f"CALL {name}({placeholders})"
    return run_proc(sql, args)

def is_connected() -> bool:
    conn = get_connection()
    if conn is None:
        return False
    try:
        conn.cursor().execute("SELECT 1")
        return True
    except:
        return False
