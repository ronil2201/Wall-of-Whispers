"""
Timezone utilities for displaying correct local time
Converts UTC timestamps from database to local timezone
"""

from datetime import datetime
import pytz

# Set your timezone here (India Standard Time)
LOCAL_TIMEZONE = pytz.timezone('Asia/Kolkata')  # IST (UTC+5:30)

def format_timestamp(utc_timestamp_str, include_time=True):
    """
    Convert UTC timestamp string to local timezone and format it nicely
    
    Args:
        utc_timestamp_str: Timestamp string from database (e.g., '2026-02-09 06:52:36')
        include_time: Whether to include time in output (default: True)
    
    Returns:
        Formatted string in local timezone (e.g., 'Feb 09, 2026 12:22 PM IST')
    """
    try:
        # Parse the UTC timestamp
        utc_time = datetime.strptime(utc_timestamp_str, '%Y-%m-%d %H:%M:%S')
        
        # Make it timezone aware (UTC)
        utc_time = pytz.utc.localize(utc_time)
        
        # Convert to local timezone
        local_time = utc_time.astimezone(LOCAL_TIMEZONE)
        
        if include_time:
            # Format: Feb 09, 2026 12:22 PM
            return local_time.strftime('%b %d, %Y %I:%M %p')
        else:
            # Format: Feb 09, 2026
            return local_time.strftime('%b %d, %Y')
    
    except (ValueError, AttributeError):
        # If parsing fails, return the original string
        return utc_timestamp_str


def format_timestamp_relative(utc_timestamp_str):
    """
    Convert UTC timestamp to relative time (e.g., '2 hours ago', 'just now')
    
    Args:
        utc_timestamp_str: Timestamp string from database
    
    Returns:
        Relative time string (e.g., '2 hours ago', '5 minutes ago', 'just now')
    """
    try:
        # Parse the UTC timestamp
        utc_time = datetime.strptime(utc_timestamp_str, '%Y-%m-%d %H:%M:%S')
        utc_time = pytz.utc.localize(utc_time)
        
        # Get current time in UTC
        now_utc = datetime.now(pytz.utc)
        
        # Calculate difference
        diff = now_utc - utc_time
        
        seconds = diff.total_seconds()
        
        if seconds < 60:
            return "just now"
        elif seconds < 3600:  # Less than 1 hour
            minutes = int(seconds / 60)
            return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
        elif seconds < 86400:  # Less than 1 day
            hours = int(seconds / 3600)
            return f"{hours} hour{'s' if hours != 1 else ''} ago"
        elif seconds < 604800:  # Less than 1 week
            days = int(seconds / 86400)
            return f"{days} day{'s' if days != 1 else ''} ago"
        elif seconds < 2592000:  # Less than 30 days
            weeks = int(seconds / 604800)
            return f"{weeks} week{'s' if weeks != 1 else ''} ago"
        elif seconds < 31536000:  # Less than 1 year
            months = int(seconds / 2592000)
            return f"{months} month{'s' if months != 1 else ''} ago"
        else:
            years = int(seconds / 31536000)
            return f"{years} year{'s' if years != 1 else ''} ago"
    
    except (ValueError, AttributeError):
        return utc_timestamp_str


def get_current_time_local():
    """
    Get current time in local timezone
    
    Returns:
        datetime object in local timezone
    """
    return datetime.now(LOCAL_TIMEZONE)


def get_current_time_utc_string():
    """
    Get current time in UTC as a string formatted for database storage
    
    Returns:
        String in format 'YYYY-MM-DD HH:MM:SS'
    """
    return datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')