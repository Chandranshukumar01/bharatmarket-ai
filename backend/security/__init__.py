"""
Security Module - CB-005 Implementation
======================================

This module provides production-grade security features:
- Secrets management with rotation tracking
- Resource ownership enforcement  
- RBAC (Role-Based Access Control)
- Audit logging for security events

Components:
- secrets.py: Secrets management and health monitoring
- ownership.py: Resource ownership decorators and middleware
- rbac.py: Role-based access control
- audit.py: Security event audit logging
"""

from .secrets import (
    SecretsManager,
    SecretStatus,
    SecretMetadata,
    secrets_manager,
    check_secrets_health,
    validate_secrets_in_ci
)

__all__ = [
    'SecretsManager',
    'SecretStatus', 
    'SecretMetadata',
    'secrets_manager',
    'check_secrets_health',
    'validate_secrets_in_ci'
]
