"""Elite tests for governance - Industrial-grade coverage.

Tests for governance policies, compliance checks, access control,
audit logging, and policy enforcement.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock

import json
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Union
from enum import Enum


@pytest.mark.unit
class TestGovernancePolicy:
    """Elite tests for governance policy implementation."""
    
    @pytest.mark.unit
    def test_policy_initialization(self):
        """Test policy initialization with default settings."""
        from backend.utils.governance import GovernancePolicy
        
        policy = GovernancePolicy()
        
        assert policy.name is not None
        assert policy.version is not None
        assert policy.rules is not None
        assert policy.enforcement_level is not None
        assert policy.is_active is True
    
    @pytest.mark.unit
    def test_policy_custom_initialization(self):
        """Test policy initialization with custom settings."""
        from backend.utils.governance import GovernancePolicy
        
        rules = {
            "data_access": {
                "required_roles": ["admin", "data_analyst"],
                "max_retention_days": 365,
                "encryption_required": True
            },
            "api_usage": {
                "rate_limit": 1000,
                "burst_limit": 100,
                "quota_window": 3600
            }
        }
        
        policy = GovernancePolicy(
            name="custom_policy",
            version="2.0",
            rules=rules,
            enforcement_level="strict",
            description="Custom governance policy"
        )
        
        assert policy.name == "custom_policy"
        assert policy.version == "2.0"
        assert policy.rules == rules
        assert policy.enforcement_level == "strict"
        assert policy.description == "Custom governance policy"
    
    @pytest.mark.unit
    def test_policy_rule_validation(self):
        """Test policy rule validation."""
        from backend.utils.governance import GovernancePolicy
        
        policy = GovernancePolicy()
        
        # Valid rule
        valid_rule = {
            "condition": "user.role == 'admin'",
            "action": "allow",
            "priority": 1
        }
        
        assert policy.validate_rule(valid_rule) is True
        
        # Invalid rule - missing condition
        invalid_rule = {
            "action": "allow",
            "priority": 1
        }
        
        assert policy.validate_rule(invalid_rule) is False
        
        # Invalid rule - invalid priority
        invalid_rule2 = {
            "condition": "user.role == 'admin'",
            "action": "allow",
            "priority": -1
        }
        
        assert policy.validate_rule(invalid_rule2) is False
    
    @pytest.mark.unit
    def test_policy_rule_addition(self):
        """Test adding rules to policy."""
        from backend.utils.governance import GovernancePolicy
        
        policy = GovernancePolicy()
        
        rule = {
            "name": "data_access_rule",
            "condition": "user.has_permission('data_read')",
            "action": "allow",
            "priority": 1
        }
        
        policy.add_rule(rule)
        
        assert "data_access_rule" in policy.rules
        assert policy.rules["data_access_rule"]["condition"] == "user.has_permission('data_read')"
    
    @pytest.mark.unit
    def test_policy_rule_removal(self):
        """Test removing rules from policy."""
        from backend.utils.governance import GovernancePolicy
        
        policy = GovernancePolicy()
        
        # Add a rule first
        rule = {
            "name": "test_rule",
            "condition": "user.role == 'admin'",
            "action": "allow",
            "priority": 1
        }
        policy.add_rule(rule)
        
        # Remove the rule
        policy.remove_rule("test_rule")
        
        assert "test_rule" not in policy.rules
    
    @pytest.mark.unit
    def test_policy_rule_update(self):
        """Test updating existing rules."""
        from backend.utils.governance import GovernancePolicy
        
        policy = GovernancePolicy()
        
        # Add initial rule
        rule = {
            "name": "api_rate_limit",
            "condition": "request.path.startswith('/api/')",
            "action": "rate_limit",
            "limit": 100,
            "priority": 2
        }
        policy.add_rule(rule)
        
        # Update rule
        updated_rule = {
            "condition": "request.path.startswith('/api/')",
            "action": "rate_limit",
            "limit": 200,  # Increased limit
            "priority": 2
        }
        policy.update_rule("api_rate_limit", updated_rule)
        
        assert policy.rules["api_rate_limit"]["limit"] == 200
    
    @pytest.mark.unit
    def test_policy_evaluation(self):
        """Test policy evaluation against context."""
        from backend.utils.governance import GovernancePolicy
        
        policy = GovernancePolicy()
        
        # Add access control rule
        rule = {
            "name": "admin_access",
            "condition": "context.user.role == 'admin'",
            "action": "allow",
            "priority": 1
        }
        policy.add_rule(rule)
        
        # Test with admin user
        admin_context = {
            "user": {"role": "admin", "id": "user1"},
            "resource": "sensitive_data",
            "action": "read"
        }
        
        result = policy.evaluate(admin_context)
        
        assert result["decision"] == "allow"
        assert result["matched_rules"] == ["admin_access"]
        
        # Test with non-admin user
        user_context = {
            "user": {"role": "user", "id": "user2"},
            "resource": "sensitive_data",
            "action": "read"
        }
        
        result = policy.evaluate(user_context)
        
        assert result["decision"] == "deny"
        assert len(result["matched_rules"]) == 0


@pytest.mark.unit
class TestGovernanceEngine:
    """Elite tests for governance engine implementation."""
    
    @pytest.mark.unit
    def test_governance_engine_initialization(self):
        """Test governance engine initialization."""
        from backend.utils.governance import GovernanceEngine
        
        engine = GovernanceEngine()
        
        assert engine.policies is not None
        assert engine.policy_cache is not None
        assert engine.audit_log is not None
        assert engine.is_running is False
    
    @pytest.mark.unit
    def test_governance_engine_policy_registration(self):
        """Test registering policies with engine."""
        from backend.utils.governance import GovernanceEngine, GovernancePolicy
        
        engine = GovernanceEngine()
        
        policy = GovernancePolicy(
            name="data_protection",
            version="1.0",
            rules={"encryption": {"required": True}}
        )
        
        engine.register_policy(policy)
        
        assert "data_protection" in engine.policies
        assert engine.policies["data_protection"].version == "1.0"
    
    @pytest.mark.unit
    def test_governance_engine_policy_unregistration(self):
        """Test unregistering policies from engine."""
        from backend.utils.governance import GovernanceEngine, GovernancePolicy
        
        engine = GovernanceEngine()
        
        policy = GovernancePolicy(name="test_policy")
        engine.register_policy(policy)
        
        engine.unregister_policy("test_policy")
        
        assert "test_policy" not in engine.policies
    
    @pytest.mark.unit
    def test_governance_engine_access_decision(self):
        """Test making access decisions."""
        from backend.utils.governance import GovernanceEngine, GovernancePolicy
        
        engine = GovernanceEngine()
        
        # Register access control policy
        policy = GovernancePolicy(
            name="access_control",
            rules={
                "admin_full_access": {
                    "condition": "context.user.role == 'admin'",
                    "action": "allow",
                    "priority": 1
                },
                "user_limited_access": {
                    "condition": "context.user.role == 'user' and context.action in ['read']",
                    "action": "allow",
                    "priority": 2
                }
            }
        )
        engine.register_policy(policy)
        
        # Test admin access
        admin_context = {
            "user": {"role": "admin", "id": "admin1"},
            "resource": "all_resources",
            "action": "delete"
        }
        
        decision = engine.make_decision(admin_context)
        
        assert decision["allowed"] is True
        assert decision["policy"] == "access_control"
        assert decision["matched_rules"] == ["admin_full_access"]
        
        # Test user limited access
        user_context = {
            "user": {"role": "user", "id": "user1"},
            "resource": "public_data",
            "action": "read"
        }
        
        decision = engine.make_decision(user_context)
        
        assert decision["allowed"] is True
        assert decision["matched_rules"] == ["user_limited_access"]
        
        # Test user denied access
        user_delete_context = {
            "user": {"role": "user", "id": "user1"},
            "resource": "public_data",
            "action": "delete"
        }
        
        decision = engine.make_decision(user_delete_context)
        
        assert decision["allowed"] is False
    
    @pytest.mark.unit
    def test_governance_engine_policy_priority(self):
        """Test policy priority handling."""
        from backend.utils.governance import GovernanceEngine, GovernancePolicy
        
        engine = GovernanceEngine()
        
        # Register conflicting policies with different priorities
        high_priority_policy = GovernancePolicy(
            name="high_priority",
            priority=10,
            rules={
                "deny_rule": {
                    "condition": "context.user.department == 'finance'",
                    "action": "deny",
                    "priority": 1
                }
            }
        )
        
        low_priority_policy = GovernancePolicy(
            name="low_priority",
            priority=1,
            rules={
                "allow_rule": {
                    "condition": "context.user.department == 'finance'",
                    "action": "allow",
                    "priority": 1
                }
            }
        )
        
        engine.register_policy(low_priority_policy)
        engine.register_policy(high_priority_policy)
        
        finance_context = {
            "user": {"department": "finance", "id": "user1"},
            "resource": "financial_data",
            "action": "read"
        }
        
        decision = engine.make_decision(finance_context)
        
        # High priority policy should win
        assert decision["allowed"] is False
        assert decision["policy"] == "high_priority"
    
    @pytest.mark.unit
    def test_governance_engine_audit_logging(self):
        """Test audit logging functionality."""
        from backend.utils.governance import GovernanceEngine, GovernancePolicy
        
        engine = GovernanceEngine()
        
        policy = GovernancePolicy(
            name="audit_test",
            rules={"test_rule": {"condition": "True", "action": "allow"}}
        )
        engine.register_policy(policy)
        
        context = {
            "user": {"id": "user1"},
            "resource": "test_resource",
            "action": "read"
        }
        
        decision = engine.make_decision(context)
        
        # Check audit log
        audit_entries = engine.get_audit_log()
        
        assert len(audit_entries) > 0
        last_entry = audit_entries[-1]
        
        assert "timestamp" in last_entry
        assert "policy" in last_entry
        assert "context" in last_entry
        assert "decision" in last_entry
        assert last_entry["policy"] == "audit_test"
        assert last_entry["decision"]["allowed"] is True
    
    @pytest.mark.unit
    def test_governance_engine_compliance_check(self):
        """Test compliance checking functionality."""
        from backend.utils.governance import GovernanceEngine, GovernancePolicy
        
        engine = GovernanceEngine()
        
        # Register compliance policies
        gdpr_policy = GovernancePolicy(
            name="gdpr_compliance",
            rules={
                "data_retention": {
                    "condition": "context.data_type == 'personal'",
                    "action": "require_consent",
                    "max_retention_days": 365
                },
                "encryption": {
                    "condition": "context.data_sensitivity == 'high'",
                    "action": "require_encryption"
                }
            }
        )
        
        engine.register_policy(gdpr_policy)
        
        # Test compliance scenarios
        compliant_context = {
            "data_type": "personal",
            "data_sensitivity": "high",
            "has_consent": True,
            "is_encrypted": True
        }
        
        compliance_result = engine.check_compliance(compliant_context)
        
        assert compliance_result["compliant"] is True
        assert len(compliance_result["violations"]) == 0
        
        # Test non-compliant scenario
        non_compliant_context = {
            "data_type": "personal",
            "data_sensitivity": "high",
            "has_consent": False,
            "is_encrypted": False
        }
        
        compliance_result = engine.check_compliance(non_compliant_context)
        
        assert compliance_result["compliant"] is False
        assert len(compliance_result["violations"]) > 0


@pytest.mark.unit
class TestGovernanceAccessControl:
    """Elite tests for governance access control mechanisms."""
    
    @pytest.mark.unit
    def test_role_based_access_control(self):
        """Test role-based access control (RBAC)."""
        from backend.utils.governance import RBACController
        
        rbac = RBACController()
        
        # Define roles and permissions
        rbac.define_role("admin", ["read", "write", "delete", "manage"])
        rbac.define_role("analyst", ["read", "write"])
        rbac.define_role("viewer", ["read"])
        
        # Assign roles to users
        rbac.assign_role("user1", "admin")
        rbac.assign_role("user2", "analyst")
        rbac.assign_role("user3", "viewer")
        
        # Test permissions
        assert rbac.has_permission("user1", "delete") is True
        assert rbac.has_permission("user2", "delete") is False
        assert rbac.has_permission("user3", "read") is True
        assert rbac.has_permission("user3", "write") is False
    
    @pytest.mark.unit
    def test_attribute_based_access_control(self):
        """Test attribute-based access control (ABAC)."""
        from backend.utils.governance import ABACController
        
        abac = ABACController()
        
        # Define attribute-based policies
        policy = {
            "name": "department_data_access",
            "rules": [
                {
                    "condition": "user.department == resource.department",
                    "effect": "allow",
                    "actions": ["read", "write"]
                },
                {
                    "condition": "user.clearance_level >= resource.sensitivity_level",
                    "effect": "allow",
                    "actions": ["read"]
                }
            ]
        }
        
        abac.add_policy(policy)
        
        # Test access requests
        request1 = {
            "user": {
                "id": "user1",
                "department": "finance",
                "clearance_level": 3
            },
            "resource": {
                "id": "resource1",
                "department": "finance",
                "sensitivity_level": 2
            },
            "action": "read"
        }
        
        result1 = abac.evaluate(request1)
        assert result1["allowed"] is True
        
        request2 = {
            "user": {
                "id": "user2",
                "department": "hr",
                "clearance_level": 1
            },
            "resource": {
                "id": "resource1",
                "department": "finance",
                "sensitivity_level": 2
            },
            "action": "read"
        }
        
        result2 = abac.evaluate(request2)
        assert result2["allowed"] is False
    
    @pytest.mark.unit
    def test_time_based_access_control(self):
        """Test time-based access control."""
        from backend.utils.governance import TimeBasedAccessController
        
        tbac = TimeBasedAccessController()
        
        # Define time-based restrictions
        tbac.add_time_restriction(
            "after_hours_access",
            allowed_hours=(9, 17),  # 9 AM to 5 PM
            allowed_days=[0, 1, 2, 3, 4],  # Monday to Friday
            timezone="UTC"
        )
        
        # Test during business hours
        business_time = datetime(2024, 1, 15, 14, 0, 0)  # Monday 2 PM
        assert tbac.is_access_allowed("after_hours_access", business_time) is True
        
        # Test after hours
        after_hours = datetime(2024, 1, 15, 20, 0, 0)  # Monday 8 PM
        assert tbac.is_access_allowed("after_hours_access", after_hours) is False
        
        # Test weekend
        weekend = datetime(2024, 1, 13, 14, 0, 0)  # Saturday 2 PM
        assert tbac.is_access_allowed("after_hours_access", weekend) is False
    
    @pytest.mark.unit
    def test_location_based_access_control(self):
        """Test location-based access control."""
        from backend.utils.governance import LocationBasedAccessController
        
        lbac = LocationBasedAccessController()
        
        # Define geo-fencing rules
        lbac.add_geo_fence(
            "office_access",
            allowed_locations=["office_nyc", "office_sf"],
            ip_ranges=["192.168.1.0/24", "10.0.0.0/8"]
        )
        
        # Test allowed location
        assert lbac.is_location_allowed("office_access", "office_nyc") is True
        assert lbac.is_ip_allowed("office_access", "192.168.1.100") is True
        
        # Test denied location
        assert lbac.is_location_allowed("office_access", "remote_home") is False
        assert lbac.is_ip_allowed("office_access", "203.0.113.1") is False


@pytest.mark.unit
class TestGovernanceCompliance:
    """Elite tests for governance compliance and auditing."""
    
    @pytest.mark.unit
    def test_compliance_report_generation(self):
        """Test compliance report generation."""
        from backend.utils.governance import ComplianceReporter
        
        reporter = ComplianceReporter()
        
        # Add compliance data
        reporter.add_compliance_check(
            policy="gdpr",
            check="data_retention",
            status="pass",
            timestamp=datetime.now(),
            details="All personal data retained within 365 days"
        )
        
        reporter.add_compliance_check(
            policy="gdpr",
            check="encryption",
            status="fail",
            timestamp=datetime.now(),
            details="Some data not encrypted at rest"
        )
        
        # Generate report
        report = reporter.generate_report(
            start_date=datetime.now() - timedelta(days=30),
            end_date=datetime.now()
        )
        
        assert "summary" in report
        assert "details" in report
        assert "recommendations" in report
        assert report["summary"]["total_checks"] == 2
        assert report["summary"]["passed_checks"] == 1
        assert report["summary"]["failed_checks"] == 1
    
    @pytest.mark.unit
    def test_audit_trail_integrity(self):
        """Test audit trail integrity verification."""
        from backend.utils.governance import AuditTrail
        
        audit = AuditTrail()
        
        # Add audit entries
        entry1 = {
            "timestamp": datetime.now(),
            "user": "user1",
            "action": "data_access",
            "resource": "sensitive_data",
            "result": "allowed"
        }
        
        entry2 = {
            "timestamp": datetime.now(),
            "user": "user2",
            "action": "data_modification",
            "resource": "config_data",
            "result": "denied"
        }
        
        audit.add_entry(entry1)
        audit.add_entry(entry2)
        
        # Verify integrity
        integrity_check = audit.verify_integrity()
        
        assert integrity_check["valid"] is True
        assert integrity_check["total_entries"] == 2
        assert integrity_check["tampered_entries"] == 0
    
    @pytest.mark.unit
    def test_policy_violation_detection(self):
        """Test policy violation detection."""
        from backend.utils.governance import ViolationDetector
        
        detector = ViolationDetector()
        
        # Define violation patterns
        detector.add_violation_pattern(
            "unauthorized_access",
            condition="action == 'access' and result == 'denied' and user.role != 'admin'",
            severity="high"
        )
        
        detector.add_violation_pattern(
            "suspicious_activity",
            condition="action_count > 100 in 1 hour",
            severity="medium"
        )
        
        # Test violation detection
        activities = [
            {"user": "user1", "action": "access", "result": "denied", "timestamp": datetime.now()},
            {"user": "user1", "action": "access", "result": "denied", "timestamp": datetime.now()},
        ]
        
        violations = detector.detect_violations(activities)
        
        assert len(violations) > 0
        assert violations[0]["pattern"] == "unauthorized_access"
        assert violations[0]["severity"] == "high"
    
    @pytest.mark.unit
    def test_regulatory_compliance_mapping(self):
        """Test regulatory compliance mapping."""
        from backend.utils.governance import RegulatoryComplianceMapper
        
        mapper = RegulatoryComplianceMapper()
        
        # Map regulations to policies
        mapper.add_regulation_mapping(
            regulation="GDPR",
            articles=["Article 5", "Article 25", "Article 32"],
            policies=["data_protection", "encryption", "access_control"]
        )
        
        mapper.add_regulation_mapping(
            regulation="SOX",
            sections=["Section 404"],
            policies=["audit_logging", "data_integrity"]
        )
        
        # Get compliance requirements
        gdpr_requirements = mapper.get_compliance_requirements("GDPR")
        
        assert "data_protection" in gdpr_requirements
        assert "encryption" in gdpr_requirements
        assert "access_control" in gdpr_requirements
        
        # Check policy coverage
        coverage = mapper.check_policy_coverage(["data_protection", "encryption"])
        
        assert "GDPR" in coverage
        assert coverage["GDPR"]["coverage_percentage"] > 0


@pytest.mark.unit
class TestGovernanceErrorHandling:
    """Elite tests for governance error handling."""
    
    @pytest.mark.unit
    def test_invalid_policy_handling(self):
        """Test handling of invalid policies."""
        from backend.utils.governance import GovernanceEngine
        
        engine = GovernanceEngine()
        
        # Try to register invalid policy
        with pytest.raises(ValueError):
            from backend.utils.governance import GovernancePolicy
            invalid_policy = GovernancePolicy(
                name="invalid",
                rules=None  # Invalid rules
            )
            engine.register_policy(invalid_policy)
    
    @pytest.mark.unit
    def test_malformed_context_handling(self):
        """Test handling of malformed evaluation contexts."""
        from backend.utils.governance import GovernanceEngine, GovernancePolicy
        
        engine = GovernanceEngine()
        
        policy = GovernancePolicy(
            name="test_policy",
            rules={"test_rule": {"condition": "True", "action": "allow"}}
        )
        engine.register_policy(policy)
        
        # Test with None context
        with pytest.raises(ValueError):
            engine.make_decision(None)
        
        # Test with empty context
        with pytest.raises(ValueError):
            engine.make_decision({})
        
        # Test with malformed context
        malformed_context = {"invalid": "structure"}
        decision = engine.make_decision(malformed_context)
        
        # Should handle gracefully
        assert "allowed" in decision
        assert decision["allowed"] is False
    
    @pytest.mark.unit
    def test_policy_conflict_resolution(self):
        """Test policy conflict resolution."""
        from backend.utils.governance import GovernanceEngine, GovernancePolicy
        
        engine = GovernanceEngine()
        
        # Create conflicting policies
        allow_policy = GovernancePolicy(
            name="allow_policy",
            rules={"allow_rule": {"condition": "True", "action": "allow"}}
        )
        
        deny_policy = GovernancePolicy(
            name="deny_policy",
            rules={"deny_rule": {"condition": "True", "action": "deny"}}
        )
        
        engine.register_policy(allow_policy)
        engine.register_policy(deny_policy)
        
        context = {"user": "test_user", "resource": "test_resource", "action": "read"}
        
        decision = engine.make_decision(context)
        
        # Should handle conflicts (typically deny by default)
        assert decision["allowed"] is False
        assert "conflict" in decision.get("resolution", "")
    
    @pytest.mark.unit
    def test_governance_service_availability(self):
        """Test governance service availability handling."""
        from backend.utils.governance import GovernanceEngine
        
        engine = GovernanceEngine()
        
        # Simulate service degradation
        with patch.object(engine, 'policies', None):
            with pytest.raises(RuntimeError):
                engine.make_decision({"user": "test", "resource": "test", "action": "read"})
        
        # Test fallback behavior
        engine.enable_fallback_mode()
        
        decision = engine.make_decision({"user": "test", "resource": "test", "action": "read"})
        
        # Should provide safe default
        assert decision["allowed"] is False
        assert decision["fallback_mode"] is True
    
    @pytest.mark.unit
    def test_governance_logging_and_monitoring(self):
        """Test governance logging and monitoring."""
        from backend.utils.governance import GovernanceEngine
        
        engine = GovernanceEngine()
        
        with patch('backend.utils.governance.logger') as mock_logger:
            # Register policy
            from backend.utils.governance import GovernancePolicy
            policy = GovernancePolicy(name="test_policy")
            engine.register_policy(policy)
            
            # Should log policy registration
            mock_logger.info.assert_called()
            
            # Make decision
            context = {"user": "test", "resource": "test", "action": "read"}
            engine.make_decision(context)
            
            # Should log decision
            mock_logger.debug.assert_called()
