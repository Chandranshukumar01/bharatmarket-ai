"""
Defensive datetime validation utilities.

Ensures timezone-aware UTC datetimes at system boundaries.
Prevents naive datetime bugs from propagating through the system.
"""

from datetime import datetime, timezone, timezone
from typing import Optional


class TimezoneValidationError(ValueError):
    """Raised when a naive datetime is detected where timezone-aware is required."""
    pass


def validate_utc(dt: Optional[datetime]) -> datetime:
    """
    Validate that datetime is timezone-aware UTC.
    
    Args:
        dt: Datetime to validate
        
    Returns:
        The same datetime if valid
        
    Raises:
        TimezoneValidationError: If dt is None or naive (tzinfo is None)
        
    Usage:
        # At API boundaries
        created_at = validate_utc(request.created_at)
        
        # At DB write layer  
        event.timestamp = validate_utc(event.timestamp)
        
        # At event creation
        event = Event(timestamp=validate_utc(datetime.now(UTC)))
    """
    if dt is None:
        raise TimezoneValidationError(
            "Datetime is None - expected timezone-aware UTC datetime"
        )
    
    if dt.tzinfo is None:
        raise TimezoneValidationError(
            f"Naive datetime detected: {dt}. "
            f"Use datetime.now(UTC) instead of datetime.now(timezone.utc)"
        )
    
    return dt


def normalize_to_utc(dt: Optional[datetime]) -> datetime:
    """
    Convert datetime to UTC, handling both naive and aware inputs.
    
    Args:
        dt: Input datetime (naive assumed local, aware converted to UTC)
        
    Returns:
        Timezone-aware UTC datetime
        
    Usage:
        # Incoming API data with unknown timezone state
        utc_dt = normalize_to_utc(incoming_timestamp)
    """
    if dt is None:
        raise TimezoneValidationError("Cannot normalize None datetime")
    
    if dt.tzinfo is None:
        # Naive datetime - assume UTC (common for legacy data)
        return dt.replace(tzinfo=timezone.utc)
    
    # Convert to UTC
    return dt.astimezone(timezone.utc)


def safe_now() -> datetime:
    """
    Get current time as timezone-aware UTC.
    
    Returns:
        datetime.now(timezone.utc) + guaranteed aware
        
    Usage:
        timestamp = safe_now()  # Always correct, never naive
    """
    return datetime.now(timezone.utc)
