"""Database migration verification script.

Ensures migrations are up to date before deployment.
"""

import asyncio
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import create_async_engine


async def verify_migrations():
    """Verify database migrations are current."""
    try:
        # Check if alembic is in sync
        from alembic import command
        from alembic.config import Config
        
        alembic_cfg = Config("alembic.ini")
        
        # Get current revision
        from alembic.script import ScriptDirectory
        script = ScriptDirectory.from_config(alembic_cfg)
        head_revision = script.get_current_head()
        
        print(f"Expected head revision: {head_revision}")
        
        # Check if database is at head
        from alembic.runtime import migration
        from backend.db.session import engine
        
        with engine.connect() as conn:
            context = migration.MigrationContext.configure(conn)
            current_rev = context.get_current_revision()
            
            print(f"Database current revision: {current_rev}")
            
            if current_rev != head_revision:
                print(f"❌ Migrations out of sync!")
                print(f"   Database: {current_rev}")
                print(f"   Expected: {head_revision}")
                print("\nRun: alembic upgrade head")
                return False
            else:
                print("✅ Migrations are up to date")
                return True
                
    except Exception as e:
        print(f"❌ Error verifying migrations: {e}")
        return False


async def check_migration_conflicts():
    """Check for potential migration conflicts."""
    from alembic.script import ScriptDirectory
    from alembic.config import Config
    
    alembic_cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(alembic_cfg)
    
    # Get all heads (should be only one)
    heads = script.get_heads()
    
    if len(heads) > 1:
        print(f"❌ Migration conflict detected!")
        print(f"   Multiple heads: {heads}")
        print("\nResolve by merging migrations:")
        print("  alembic merge -m 'merge' <head1> <head2>")
        return False
    
    print(f"✅ No migration conflicts (head: {heads[0] if heads else 'None'})")
    return True


async def validate_migration_chain():
    """Validate migration chain integrity."""
    from alembic.script import ScriptDirectory
    from alembic.config import Config
    
    alembic_cfg = Config("alembic.ini")
    script = ScriptDirectory.from_config(alembic_cfg)
    
    try:
        # Walk the migration chain
        for rev in script.walk_revisions():
            if rev.down_revision:
                # Verify down revision exists
                try:
                    script.get_revision(rev.down_revision)
                except Exception:
                    print(f"❌ Broken migration chain at {rev.revision}")
                    print(f"   Missing down revision: {rev.down_revision}")
                    return False
        
        print("✅ Migration chain is valid")
        return True
        
    except Exception as e:
        print(f"❌ Error validating migration chain: {e}")
        return False


async def main():
    """Main verification routine."""
    print("=" * 60)
    print("DATABASE MIGRATION VERIFICATION")
    print("=" * 60)
    
    results = []
    
    print("\n1. Checking migrations are up to date...")
    results.append(await verify_migrations())
    
    print("\n2. Checking for migration conflicts...")
    results.append(await check_migration_conflicts())
    
    print("\n3. Validating migration chain...")
    results.append(await validate_migration_chain())
    
    print("\n" + "=" * 60)
    if all(results):
        print("✅ ALL CHECKS PASSED - Ready for deployment")
        return 0
    else:
        print("❌ CHECKS FAILED - Fix issues before deployment")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
