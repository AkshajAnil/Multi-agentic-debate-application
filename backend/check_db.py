import sys
sys.path.insert(0, '.')
from app.config import settings
from sqlalchemy import create_engine, text

engine = create_engine(settings.database_url)
try:
    with engine.connect() as conn:
        tables = conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public'")).fetchall()
        print("=== TABLES ===")
        for t in tables:
            print(f"  {t[0]}")

        print()
        users = conn.execute(text("SELECT COUNT(*) FROM users")).scalar()
        print(f"=== USERS: {users} rows ===")
        if users > 0:
            rows = conn.execute(text("SELECT id, email, name, created_at FROM users LIMIT 10")).fetchall()
            for r in rows:
                print(f"  {r[1]} | {r[2]} | {r[3]}")

        print()
        runs = conn.execute(text("SELECT COUNT(*) FROM debate_runs")).scalar()
        print(f"=== DEBATE_RUNS: {runs} rows ===")
        if runs > 0:
            rows = conn.execute(text(
                "SELECT id, user_email, topic, context_source, created_at "
                "FROM debate_runs ORDER BY created_at DESC LIMIT 5"
            )).fetchall()
            for r in rows:
                print(f"  [{r[4]}] topic='{r[2][:50]}' source={r[3]} user={r[1]}")
        else:
            print("  NO ROWS FOUND")

except Exception as e:
    print(f"DB ERROR: {e}")
