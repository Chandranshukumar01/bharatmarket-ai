import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from dotenv import load_dotenv

load_dotenv()

async def test_connection():
    database_url = os.getenv("DATABASE_URL")
    print(f"🔄 Attempting connection to: {database_url.split('@')[-1]}")  # Hide password

    # Fallback to Direct Connection for debugging (bypassing pooler region issues)
    # Format: postgresql://postgres:[password]@db.[project-ref].supabase.co:5432/postgres
    if "pooler.supabase.com" in database_url:
        print("⚠️  Pooler connection failed. Retrying with Direct Connection...")
        # Extract password and project ID safely
        try:
            # Assumes format: postgresql://postgres.[project]:[password]@[host]:6543/postgres
            parts = database_url.split(":")
            password = parts[2].split("@")[0]
            project_id = parts[1].split(".")[1]
            database_url = f"postgresql+asyncpg://postgres:{password}@db.{project_id}.supabase.co:5432/postgres"
            print(f"🔄 Retrying with: db.{project_id}.supabase.co:5432")
        except Exception:
             print("⚠️  Could not parse URL for direct connection fallback.")

    # SQLAlchemy async engine requires the driver in the URL scheme
    
    # SQLAlchemy async engine requires the driver in the URL scheme
    if database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+asyncpg://")

    try:
        engine = create_async_engine(database_url, echo=False)
        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT version();"))
            version = result.scalar()
            print(f"✅ Connection Successful!")
            print(f"ℹ️  Postgres Version: {version}")
    except Exception as e:
        print(f"❌ Connection Failed: {e}")
    finally:
        await engine.dispose()

if __name__ == "__main__":
    asyncio.run(test_connection())
