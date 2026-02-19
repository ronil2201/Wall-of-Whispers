"""
notifications_routes.py
-----------------------
All notification-related routes for Secret Platform.

Registers automatically via the register(app) pattern used by this project.
In app.py, simply add:

    from notifications_routes import register as register_notifications
    register_notifications(app)

Also call  create_notification(...)  from your like/comment/reaction handlers.
"""

from flask import jsonify, request, session, render_template, redirect, url_for
from functools import wraps
from model import get_db


# ─────────────────────────────────────────────
# Helper: login guard
# ─────────────────────────────────────────────
def _login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('user'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return wrapper


# ─────────────────────────────────────────────
# DB: create table on first run
# ─────────────────────────────────────────────
def init_notifications_db():
    """Create the notifications table if it doesn't exist."""
    db = get_db()
    db.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            recipient   TEXT    NOT NULL,          -- username who receives the alert
            actor       TEXT    NOT NULL,          -- username who triggered it (or 'system')
            type        TEXT    NOT NULL,          -- 'like' | 'comment' | 'reply' | 'reaction'
            message     TEXT    NOT NULL,          -- human-readable text
            secret_id   INTEGER,                  -- nullable FK to secrets.id
            secret_title TEXT,                    -- cached title for display
            link        TEXT,                     -- URL to navigate to
            read        INTEGER NOT NULL DEFAULT 0,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
        )
    """)
    db.commit()


# ─────────────────────────────────────────────
# Public helper: create a notification
# ─────────────────────────────────────────────
def create_notification(recipient, actor, notif_type, message,
                        secret_id=None, secret_title=None, link=None):
    """
    Insert a notification row.  Call this from your like / comment / reaction handlers.

    Parameters
    ----------
    recipient    : str   – username of the person who should receive the alert
    actor        : str   – username of the person doing the action
    notif_type   : str   – 'like' | 'comment' | 'reply' | 'reaction'
    message      : str   – e.g. "stranger liked your secret"
    secret_id    : int   – secrets.id (optional)
    secret_title : str   – short title for the panel preview (optional)
    link         : str   – URL the notification links to (optional)
    """
    # Don't notify yourself
    if recipient == actor:
        return

    db = get_db()
    db.execute("""
        INSERT INTO notifications (recipient, actor, type, message, secret_id, secret_title, link)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (recipient, actor, notif_type, message, secret_id, secret_title, link))
    db.commit()


# ─────────────────────────────────────────────
# API: GET /api/notifications
# ─────────────────────────────────────────────
@_login_required
def api_get_notifications():
    """
    Return the latest notifications for the logged-in user.

    Query params:
      limit   – max items to return (default 15, max 50)
      offset  – pagination offset (default 0)
    """
    user  = session['user']
    limit = min(int(request.args.get('limit', 15)), 50)
    offset = int(request.args.get('offset', 0))

    db     = get_db()
    cursor = db.cursor()

    # Unread count
    cursor.execute(
        "SELECT COUNT(*) FROM notifications WHERE recipient = ? AND read = 0",
        (user,)
    )
    unread_count = cursor.fetchone()[0]

    # Notification rows
    cursor.execute("""
        SELECT id, actor, type, message, secret_id, secret_title, link, read, created_at
        FROM   notifications
        WHERE  recipient = ?
        ORDER  BY created_at DESC
        LIMIT  ? OFFSET ?
    """, (user, limit, offset))

    rows = cursor.fetchall()
    notifications = [
        {
            'id':           row[0],
            'actor':        row[1],
            'type':         row[2],
            'message':      row[3],
            'secret_id':    row[4],
            'secret_title': row[5],
            'link':         row[6],
            'read':         bool(row[7]),
            'created_at':   row[8],
        }
        for row in rows
    ]

    return jsonify({
        'notifications': notifications,
        'unread_count':  unread_count,
        'limit':         limit,
        'offset':        offset,
    })


# ─────────────────────────────────────────────
# API: POST /api/notifications/mark-all-read
# ─────────────────────────────────────────────
@_login_required
def api_mark_all_read():
    """Mark every notification for the current user as read."""
    user = session['user']
    db   = get_db()
    db.execute("UPDATE notifications SET read = 1 WHERE recipient = ?", (user,))
    db.commit()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────
# API: POST /api/notifications/<id>/read
# ─────────────────────────────────────────────
@_login_required
def api_mark_one_read(notif_id):
    """Mark a single notification as read (only if it belongs to the user)."""
    user = session['user']
    db   = get_db()
    db.execute(
        "UPDATE notifications SET read = 1 WHERE id = ? AND recipient = ?",
        (notif_id, user)
    )
    db.commit()
    return jsonify({'ok': True})


# ─────────────────────────────────────────────
# Page: GET /notifications  (full-page view)
# ─────────────────────────────────────────────
def notifications_page():
    """Full notifications page (all-time history)."""
    if not session.get('user'):
        return redirect(url_for('login'))

    user   = session['user']
    db     = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT id, actor, type, message, secret_id, secret_title, link, read, created_at
        FROM   notifications
        WHERE  recipient = ?
        ORDER  BY created_at DESC
        LIMIT  100
    """, (user,))

    rows = cursor.fetchall()
    notifications = [
        {
            'id':           row[0],
            'actor':        row[1],
            'type':         row[2],
            'message':      row[3],
            'secret_id':    row[4],
            'secret_title': row[5],
            'link':         row[6],
            'read':         bool(row[7]),
            'created_at':   row[8],
        }
        for row in rows
    ]

    # Mark all as read once the user views the full page
    db.execute("UPDATE notifications SET read = 1 WHERE recipient = ?", (user,))
    db.commit()

    return render_template('notifications.html', notifications=notifications)


# ─────────────────────────────────────────────
# Register all routes (matches project pattern)
# ─────────────────────────────────────────────
def register(app):
    """
    Register all notification routes with the Flask app.
    Call this in app.py:

        from notifications_routes import register as register_notifications
        register_notifications(app)
    """
    # Create DB table on first run
    with app.app_context():
        init_notifications_db()

    app.add_url_rule(
        '/api/notifications',
        endpoint='api_get_notifications',
        view_func=api_get_notifications,
        methods=['GET'],
    )
    app.add_url_rule(
        '/api/notifications/mark-all-read',
        endpoint='api_mark_all_read',
        view_func=api_mark_all_read,
        methods=['POST'],
    )
    app.add_url_rule(
        '/api/notifications/<int:notif_id>/read',
        endpoint='api_mark_one_read',
        view_func=api_mark_one_read,
        methods=['POST'],
    )
    app.add_url_rule(
        '/notifications',
        endpoint='notifications_page',
        view_func=notifications_page,
        methods=['GET'],
    )


# ─────────────────────────────────────────────
# Integration guide (examples)
# ─────────────────────────────────────────────
#
# In your like handler (secrets_routes.py), after recording the like in DB:
#
#   from notifications_routes import create_notification
#
#   create_notification(
#       recipient    = secret_owner,   # posted_by value from secrets table
#       actor        = session['user'],
#       notif_type   = 'like',
#       message      = 'Someone ❤️ liked your secret',
#       secret_id    = secret_id,
#       secret_title = secret_title,
#       link         = url_for('secret_detail', slug=secret_slug),
#   )
#
# In your comment handler:
#
#   create_notification(
#       recipient    = secret_owner,
#       actor        = session['user'],
#       notif_type   = 'comment',
#       message      = 'Someone 💬 commented on your secret',
#       secret_id    = secret_id,
#       secret_title = secret_title,
#       link         = url_for('secret_detail', slug=secret_slug) + '#comments',
#   )
#
# For reactions (love / wow / sad / angry):
#
#   create_notification(
#       recipient    = secret_owner,
#       actor        = session['user'],
#       notif_type   = 'reaction',
#       message      = f'Someone reacted {emoji} to your secret',
#       secret_id    = secret_id,
#       secret_title = secret_title,
#       link         = url_for('secret_detail', slug=secret_slug),
#   )