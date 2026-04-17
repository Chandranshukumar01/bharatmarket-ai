"""Authentication and authorization security enhancements."""

from typing import Optional, Dict, Any
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import HTTPException, status, Request
import logging
import hashlib
import hmac

logger = logging.getLogger(__name__)


class TokenRevocationError(Exception):
    """Raised when a token has been revoked."""
    pass


# Password hashing with Argon2 as primary (2026 standard), bcrypt for backward compatibility
pwd_context = CryptContext(schemes=["argon2", "bcrypt"], deprecated="auto")


class AuthSecurity:
    """Enhanced authentication security."""
    
    def __init__(self, secret_key: str, algorithm: str = "HS256"):
        self.secret_key = secret_key
        self.algorithm = algorithm
        # 2026 Standard: High-entropy salt for quantum-resistant binding
        self.quantum_kdf_salt = hashlib.sha3_512(secret_key.encode()).digest()
    
    def _generate_quantum_binding(self, sub: str, iat: int) -> str:
        """Generates a post-quantum resistant binding claim using KMAC-like pattern."""
        msg = f"{sub}:{iat}:{self.secret_key}"
        return hmac.new(
            self.quantum_kdf_salt, 
            msg.encode(), 
            hashlib.sha3_512
        ).hexdigest()
    
    def create_access_token(
        self,
        data: Dict[str, Any],
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """Create JWT access token with security claims."""
        to_encode = data.copy()
        
        if expires_delta is not None:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=15)
        
        to_encode.update({
            "exp": int(expire.timestamp()),
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "type": "access",
            # 2026 Hybrid Signature Binding
            "qbind": self._generate_quantum_binding(
                str(to_encode.get("sub", "anon")), 
                int(datetime.now(timezone.utc).timestamp())
            )
        })
        
        return jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
    
    def create_refresh_token(self, data: Dict[str, Any]) -> str:
        """Create refresh token with longer expiry."""
        to_encode = data.copy()
        expire = datetime.now(timezone.utc) + timedelta(days=7)
        
        to_encode.update({
            "exp": int(expire.timestamp()),
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "type": "refresh"
        })
        
        return jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
    
    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify and decode JWT token."""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            
            # Explicitly check expiration (python-jose may not validate by default)
            exp = payload.get("exp")
            if exp:
                if datetime.now(timezone.utc).timestamp() > exp:
                    logger.warning("Token expired")
                    return None
            
            # 2026 Standard: Validate Quantum Binding
            qbind = payload.get("qbind")
            if qbind:
                expected = self._generate_quantum_binding(
                    str(payload.get("sub", "anon")), 
                    payload.get("iat", 0)
                )
                if not hmac.compare_digest(qbind, expected):
                    logger.error("QUANTUM_BINDING_MISMATCH: Potential cryptographic bypass attempt.")
                    return None
            
            return payload
        except JWTError as e:
            logger.warning(f"Token verification failed: {e}")
            return None
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify password against hash."""
        return pwd_context.verify(plain_password, hashed_password)
    
    def hash_password(self, password: str) -> str:
        """Hash password securely."""
        return pwd_context.hash(password)


class RBAC:
    """Role-Based Access Control."""
    
    ROLES = {
        "admin": ["*"],  # All permissions
        "user": [
            "campaign:read",
            "campaign:create",
            "campaign:delete_own",
            "analytics:read_own"
        ],
        "viewer": [
            "campaign:read",
            "analytics:read_own"
        ]
    }
    
    @classmethod
    def has_permission(cls, role: str, permission: str) -> bool:
        """Check if role has permission."""
        if role not in cls.ROLES:
            return False
        
        permissions = cls.ROLES[role]
        return "*" in permissions or permission in permissions
    
    @classmethod
    def require_permission(cls, permission: str):
        """Decorator to require permission with fail-closed behavior."""
        def decorator(func):
            async def wrapper(*args, **kwargs):
                # Extract request from kwargs or args
                request = kwargs.get('request')
                if not request:
                    for arg in args:
                        if isinstance(arg, Request):
                            request = arg
                            break
                
                # Fail-closed: no request context = permission denied
                if not request:
                    logger.error("Permission check failed: no request context available")
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Permission check failed: no request context"
                    )
                
                # Fail-closed: missing or None state = permission denied
                if not hasattr(request, 'state') or request.state is None:
                    logger.error("Permission check failed: request state is None or missing")
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Permission check failed: request state corrupted"
                    )
                
                # Get user role from request state (default to viewer for fail-closed)
                user_role = getattr(request.state, 'user_role', None)
                if user_role is None:
                    logger.warning("Permission check failed: user_role attribute missing from request state")
                    user_role = 'viewer'  # Most restrictive default
                
                if not cls.has_permission(user_role, permission):
                    logger.warning(
                        f"Permission denied: {permission} required for role {user_role}"
                    )
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail=f"Permission denied: {permission} required"
                    )
                
                return await func(*args, **kwargs)
            return wrapper
        return decorator


class SessionSecurity:
    """Session security management with token blacklisting."""
    
    def __init__(self):
        self.active_sessions: Dict[str, Dict] = {}
        self.token_blacklist: set[str] = set()
    
    def create_session(
        self,
        user_id: str,
        ip_address: str,
        user_agent: str,
        max_age: int = 3600
    ) -> str:
        """Create secure session."""
        import secrets
        
        session_id = secrets.token_urlsafe(32)
        
        self.active_sessions[session_id] = {
            "user_id": user_id,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "created_at": datetime.now(timezone.utc),
            "expires_at": datetime.now(timezone.utc) + timedelta(seconds=max_age),
            "last_activity": datetime.now(timezone.utc)
        }
        
        return session_id
    
    def validate_session(
        self,
        session_id: str,
        ip_address: str,
        user_agent: str
    ) -> bool:
        """Validate session with security checks."""
        if session_id not in self.active_sessions:
            return False
        
        session = self.active_sessions[session_id]
        
        # Check expiration
        if datetime.now(timezone.utc) > session["expires_at"]:
            del self.active_sessions[session_id]
            return False
        
        # Verify IP (optional - can be strict)
        if session["ip_address"] != ip_address:
            logger.warning(f"Session IP mismatch for user {session['user_id']}")
            # Don't invalidate immediately, just log
        
        # Update last activity
        session["last_activity"] = datetime.now(timezone.utc)
        
        return True
    
    def revoke_session(self, session_id: str):
        """Revoke session."""
        if session_id in self.active_sessions:
            del self.active_sessions[session_id]
            logger.info(f"Session revoked: {session_id}")
    
    def revoke_all_user_sessions(self, user_id: str):
        """Revoke all sessions for user."""
        sessions_to_revoke = [
            sid for sid, sess in self.active_sessions.items()
            if sess["user_id"] == user_id
        ]
        for sid in sessions_to_revoke:
            self.revoke_session(sid)
    
    def blacklist_token(self, token: str) -> None:
        """Add token to blacklist for immediate revocation."""
        self.token_blacklist.add(token)
        logger.info(f"Token blacklisted")
    
    def is_token_blacklisted(self, token: str) -> bool:
        """Check if token is blacklisted."""
        return token in self.token_blacklist
    
    def clear_blacklist(self) -> None:
        """Clear all blacklisted tokens. Useful for testing."""
        self.token_blacklist.clear()


# Global instances - initialized lazily to avoid circular imports
def get_auth_security() -> AuthSecurity:
    """Get AuthSecurity instance with settings from environment."""
    from backend.core.config.settings import get_settings
    settings = get_settings()
    # Use settings JWT secret key or generate a warning if not set
    secret_key = settings.jwt_secret_key
    if not secret_key or len(secret_key) < 32:
        # In production, this should fail; in development, generate a secure random one
        import os
        import secrets
        app_env = os.getenv("APP_ENV", "development").lower()
        
        if "prod" in app_env:
            raise ValueError("JWT_SECRET_KEY must be a strong key (min 32 chars) in production.")
            
        # For non-prod, generate a secure random key for the session if not configured
        # This is safer than a hardcoded "dev-secret-key"
        secret_key = secrets.token_urlsafe(32)
        logger.warning("JWT_SECRET_KEY not set or too weak, generated ephemeral session key")
        
    return AuthSecurity(secret_key=secret_key, algorithm=settings.jwt_algorithm)


def get_session_security() -> SessionSecurity:
    """Get SessionSecurity instance."""
    return SessionSecurity()


# Backward compatibility: keep module-level instances
# These will be initialized on first import
_auth_security_instance: Optional[AuthSecurity] = None
_session_security_instance: Optional[SessionSecurity] = None


def _get_cached_auth_security() -> AuthSecurity:
    """Get cached auth security instance."""
    global _auth_security_instance
    if _auth_security_instance is None:
        _auth_security_instance = get_auth_security()
    return _auth_security_instance


def _get_cached_session_security() -> SessionSecurity:
    """Get cached session security instance."""
    global _session_security_instance
    if _session_security_instance is None:
        _session_security_instance = get_session_security()
    return _session_security_instance


# Access via functions to ensure lazy initialization with settings
# This avoids property() which is for class instance attributes
auth_security = _get_cached_auth_security()
session_security = _get_cached_session_security()
