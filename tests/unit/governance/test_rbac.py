"""Tests for role-based access control.

BEHAVIOR: Role definition, permission assignment, role hierarchy
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest


class TestRoleDefinition:
    """Roles can be defined with permissions."""

    def test_role_definition_stores_permissions(self):
        """
        BEHAVIOR_ID: GOV_124
        BEHAVIOR: BEHAVIOR_ID: GOV_080
        """
        from apps.backend.utils.governance import RBACController

        rbac = RBACController()
        rbac.define_role("admin", ["read", "write", "delete"])

        assert "admin" in rbac.roles
        assert "delete" in rbac.roles["admin"]

    def test_multiple_roles_can_be_defined(self):
        """
        BEHAVIOR_ID: GOV_125
        BEHAVIOR: BEHAVIOR_ID: GOV_081
        """
        from apps.backend.utils.governance import RBACController

        rbac = RBACController()
        rbac.define_role("admin", ["read", "write", "delete"])
        rbac.define_role("analyst", ["read", "write"])
        rbac.define_role("viewer", ["read"])

        assert len(rbac.roles) == 3
        assert rbac.roles["viewer"] == ["read"]


class TestRoleAssignment:
    """Users can be assigned roles and checked for permissions."""

    def test_user_assigned_role_has_permissions(self):
        """
        BEHAVIOR_ID: GOV_126
        BEHAVIOR: BEHAVIOR_ID: GOV_082
        """
        from apps.backend.utils.governance import RBACController

        rbac = RBACController()
        rbac.define_role("admin", ["read", "write", "delete"])
        rbac.assign_role("user1", "admin")

        assert rbac.has_permission("user1", "delete") is True
        assert rbac.has_permission("user1", "write") is True

    def test_user_without_role_has_no_permissions(self):
        """
        BEHAVIOR_ID: GOV_127
        BEHAVIOR: BEHAVIOR_ID: GOV_083
        """
        from apps.backend.utils.governance import RBACController

        rbac = RBACController()
        rbac.define_role("admin", ["read", "write", "delete"])

        assert rbac.has_permission("user2", "read") is False

    def test_user_without_assignment_has_no_permissions(self):
        """
        BEHAVIOR_ID: GOV_128
        BEHAVIOR: BEHAVIOR_ID: GOV_084
        """
        from apps.backend.utils.governance import RBACController

        rbac = RBACController()
        rbac.define_role("admin", ["read", "write", "delete"])
        rbac.assign_role("user1", "admin")

        # Different user without role
        assert rbac.has_permission("user2", "delete") is False
