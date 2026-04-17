"""RLS startup validation tests.

These tests validate RLS configuration at application startup.
They prevent silent security failures by failing fast if RLS is misconfigured.

Critical: These should run BEFORE application starts serving traffic.
"""
import pytest
from sqlalchemy import text, inspect

from tests.integration.db.test_models import TestBase, TestBusiness, TestCustomer, TestOrder

pytestmark = [
    pytest.mark.db, 
    pytest.mark.rls, 
    pytest.mark.critical,  # These MUST pass
    pytest.mark.medium
]


class TestRLSStartupValidation:
    """Validate RLS configuration at startup time.
    
    Run these tests during app initialization to catch RLS
    misconfigurations before serving production traffic.
    """
    
    async def test_all_tenant_tables_have_rls_enabled(self, db_session):
        """
        CRITICAL: Every table with tenant data must have RLS enabled.
        
        Failure mode: If RLS is not enabled, all tenants see all data.
        """
        # Tables that must have RLS
        required_rls_tables = ['test_customers', 'test_orders']
        
        result = await db_session.execute(text("""
            SELECT relname, relrowsecurity
            FROM pg_class
            WHERE relname = ANY(:tables)
            AND relkind = 'r'
        """), {"tables": required_rls_tables})
        
        tables = {row[0]: row[1] for row in result.all()}
        
        for table_name in required_rls_tables:
            assert table_name in tables, \
                f"CRITICAL: Table {table_name} does not exist"
            
            rls_enabled = tables[table_name]
            assert rls_enabled is True, \
                f"CRITICAL SECURITY: {table_name} must have RLS enabled. " \
                f"Run: ALTER TABLE {table_name} ENABLE ROW LEVEL SECURITY"
    
    async def test_rls_force_enabled_on_tenant_tables(self, db_session):
        """
        RLS must be forced (bypass requires explicit role).
        
        Without FORCE ROW LEVEL SECURITY, table owners bypass RLS.
        """
        result = await db_session.execute(text("""
            SELECT relname, relforcerowsecurity
            FROM pg_class
            WHERE relname = ANY(ARRAY['test_customers', 'test_orders'])
            AND relkind = 'r'
        """))
        
        for table_name, force_rls in result.all():
            assert force_rls is True, \
                f"CRITICAL SECURITY: {table_name} must have FORCE RLS enabled. " \
                f"Run: ALTER TABLE {table_name} FORCE ROW LEVEL SECURITY"
    
    async def test_required_rls_policies_exist(self, db_session):
        """
        All required RLS policies must exist for each table.
        
        Missing policies = security holes.
        """
        result = await db_session.execute(text("""
            SELECT schemaname, tablename, policyname, roles, cmd, qual
            FROM pg_policies
            WHERE tablename LIKE 'test_%'
        """))
        
        policies = result.all()
        policy_keys = {(p[1], p[2], p[5]) for p in policies}  # (table, name, using_expr)
        
        # Define required policies
        # Format: (table, policy_name_pattern, using_expression_pattern)
        required_policies = [
            ('test_customers', 'tenant_isolation_select', 'business_id = current_setting'),
            ('test_customers', 'tenant_isolation_insert', 'business_id = current_setting'),
            ('test_customers', 'tenant_isolation_update', 'business_id = current_setting'),
        ]
        
        for table, policy_name, using_expr in required_policies:
            matching = [
                p for p in policies 
                if p[1] == table and policy_name in p[2]
            ]
            
            assert len(matching) > 0, \
                f"CRITICAL SECURITY: Missing RLS policy {policy_name} on {table}. " \
                f"Required policies: {required_policies}"
    
    async def test_rls_policies_are_permissive(self, db_session):
        """
        RLS policies should be permissive (allow matching rows).
        
        Restrictive policies can deny access unexpectedly.
        """
        result = await db_session.execute(text("""
            SELECT tablename, policyname, permissive
            FROM pg_policies
            WHERE tablename LIKE 'test_%'
        """))
        
        for table_name, policy_name, is_permissive in result.all():
            assert is_permissive == 'PERMISSIVE', \
                f"WARNING: {table_name}.{policy_name} is RESTRICTIVE. " \
                f"Ensure this is intentional (may deny unintended rows)"
    
    async def test_tenant_id_session_variable_configured(self, db_session):
        """
        Session variable app.tenant_id must be accessible.
        
        This is the foundation of tenant isolation.
        """
        # Test that we can set and retrieve the session variable
        test_tenant_id = "test-tenant-123"
        
        try:
            await db_session.execute(
                text(f"SET LOCAL app.tenant_id = '{test_tenant_id}'")
            )
            
            result = await db_session.execute(
                text("SELECT current_setting('app.tenant_id', true)")
            )
            actual_value = result.scalar()
            
            assert actual_value == test_tenant_id, \
                f"Session variable app.tenant_id not working: expected {test_tenant_id}, got {actual_value}"
            
            # Clean up
            await db_session.execute(text("RESET app.tenant_id"))
            
        except Exception as e:
            pytest.fail(
                f"CRITICAL: Session variable app.tenant_id not configured. "
                f"Error: {e}. "
                f"Run: ALTER DATABASE your_db SET app.tenant_id = '';"
            )
    
    async def test_rls_bypass_roles_are_explicit(self, db_session):
        """
        Document which roles can bypass RLS (security audit).
        
        Only superuser and explicit admin roles should bypass.
        """
        result = await db_session.execute(text("""
            SELECT rolname, rolbypassrls, rolsuper
            FROM pg_roles
            WHERE rolbypassrls = true OR rolsuper = true
        """))
        
        bypass_roles = [
            (row[0], row[1], row[2]) for row in result.all()
        ]
        
        # Document expected bypass roles
        expected_bypass = {'postgres'}  # Superuser always bypasses
        
        for role_name, bypass_rls, is_super in bypass_roles:
            if role_name in expected_bypass:
                continue  # Expected
            
            # Log warning for unexpected bypass roles
            print(f"WARNING: Role {role_name} can bypass RLS (bypass={bypass_rls}, super={is_super})")
    
    async def test_rls_policy_uses_indexed_column(self, db_session):
        """
        RLS policy predicates must use indexed columns.
        
        Unindexed policies cause sequential scans = performance disaster.
        """
        # Get RLS policies
        result = await db_session.execute(text("""
            SELECT tablename, policyname, qual
            FROM pg_policies
            WHERE tablename LIKE 'test_%'
        """))
        
        policies = result.all()
        
        # Get indexed columns
        result = await db_session.execute(text("""
            SELECT tablename, indexname, indexdef
            FROM pg_indexes
            WHERE tablename LIKE 'test_%'
        """))
        
        indexes = result.all()
        indexed_columns = set()
        for table, idx_name, idx_def in indexes:
            # Extract column from index definition
            if '(' in idx_def:
                col = idx_def.split('(')[1].split(')')[0].strip()
                indexed_columns.add((table, col))
        
        # Check each policy uses indexed columns
        for table_name, policy_name, using_expr in policies:
            if using_expr and 'business_id' in using_expr:
                assert (table_name, 'business_id') in indexed_columns, \
                    f"CRITICAL PERFORMANCE: {table_name}.{policy_name} uses business_id " \
                    f"but business_id is not indexed. Add: CREATE INDEX idx_{table_name}_business_id ON {table_name}(business_id)"
    
    async def test_no_public_role_can_access_all_rows(self, db_session):
        """
        PUBLIC role should not be able to bypass RLS policies.
        
        This catches accidental GRANT ALL TO PUBLIC.
        """
        result = await db_session.execute(text("""
            SELECT relname, relacl
            FROM pg_class
            WHERE relname LIKE 'test_%'
            AND relkind = 'r'
        """))
        
        for table_name, acl in result.all():
            if acl:
                # Check for PUBLIC in ACL
                acl_str = str(acl)
                assert '=arwdDxt/' not in acl_str, \
                    f"CRITICAL SECURITY: {table_name} has PUBLIC access. " \
                    f"Revoke with: REVOKE ALL ON {table_name} FROM PUBLIC"
    
    async def test_rls_policy_covers_all_operations(self, db_session):
        """
        Every table must have policies for ALL operations.
        
        Missing operation = security hole.
        """
        result = await db_session.execute(text("""
            SELECT tablename, policyname, cmd
            FROM pg_policies
            WHERE tablename LIKE 'test_%'
            ORDER BY tablename, cmd
        """))
        
        from collections import defaultdict
        table_operations = defaultdict(set)
        
        for table_name, policy_name, cmd in result.all():
            table_operations[table_name].add(cmd)
        
        # Every table should have ALL, or specific operations
        required_ops = {'SELECT', 'INSERT', 'UPDATE', 'DELETE'}
        
        for table_name, ops in table_operations.items():
            # Check if we have ALL or all specific operations
            has_all = 'ALL' in ops
            has_specific = required_ops.issubset(ops)
            
            assert has_all or has_specific, \
                f"CRITICAL SECURITY: {table_name} missing RLS policies for operations. " \
                f"Has: {ops}, Needs: {required_ops} or ALL"


class TestRLSHealthCheck:
    """Health check endpoint for RLS status."""
    
    async def test_rls_health_check_passes_when_configured(self, db_session):
        """
        Health check endpoint validates RLS configuration.
        
        Use this in Kubernetes liveness/readiness probes.
        """
        checks = {
            'rls_enabled': False,
            'policies_exist': False,
            'session_variable_works': False,
        }
        
        try:
            # Check 1: RLS enabled
            result = await db_session.execute(text("""
                SELECT COUNT(*) FROM pg_class
                WHERE relname = 'test_customers'
                AND relrowsecurity = true
            """))
            checks['rls_enabled'] = result.scalar() > 0
            
            # Check 2: Policies exist
            result = await db_session.execute(text("""
                SELECT COUNT(*) FROM pg_policies
                WHERE tablename = 'test_customers'
            """))
            checks['policies_exist'] = result.scalar() > 0
            
            # Check 3: Session variable works
            await db_session.execute(text("SET LOCAL app.tenant_id = 'health-check'"))
            result = await db_session.execute(text("SELECT current_setting('app.tenant_id', true)"))
            checks['session_variable_works'] = result.scalar() == 'health-check'
            await db_session.execute(text("RESET app.tenant_id"))
            
        except Exception as e:
            pytest.fail(f"RLS health check failed: {e}")
        
        # All checks must pass
        assert all(checks.values()), \
            f"RLS health check failed: {checks}. " \
            f"Fix before deploying to production!"
    
    async def test_rls_configuration_report(self, db_session):
        """
        Generate report of RLS configuration for audit.
        
        Run this in CI/CD to document RLS state.
        """
        report = {
            'tables_with_rls': [],
            'policies': [],
            'bypass_roles': [],
            'warnings': []
        }
        
        # Tables with RLS
        result = await db_session.execute(text("""
            SELECT relname, relrowsecurity, relforcerowsecurity
            FROM pg_class
            WHERE relname LIKE 'test_%'
            AND relkind = 'r'
        """))
        
        for table, rls_enabled, force_rls in result.all():
            report['tables_with_rls'].append({
                'table': table,
                'rls_enabled': rls_enabled,
                'force_rls': force_rls
            })
            
            if not rls_enabled:
                report['warnings'].append(f"{table}: RLS not enabled")
            if not force_rls:
                report['warnings'].append(f"{table}: FORCE RLS not enabled (owner can bypass)")
        
        # Policies
        result = await db_session.execute(text("""
            SELECT tablename, policyname, cmd, permissive
            FROM pg_policies
            WHERE tablename LIKE 'test_%'
        """))
        
        for row in result.all():
            report['policies'].append({
                'table': row[0],
                'policy': row[1],
                'operation': row[2],
                'type': row[3]
            })
        
        # Validate report
        assert len(report['tables_with_rls']) > 0, "No tables found"
        
        # Print report (visible in CI logs)
        print("\n=== RLS Configuration Report ===")
        print(f"Tables with RLS: {len(report['tables_with_rls'])}")
        print(f"Policies: {len(report['policies'])}")
        if report['warnings']:
            print(f"Warnings: {report['warnings']}")
        print("================================\n")
        
        # Report should have no critical warnings
        critical_warnings = [
            w for w in report['warnings'] 
            if 'RLS not enabled' in w
        ]
        assert len(critical_warnings) == 0, \
            f"CRITICAL RLS issues: {critical_warnings}"
