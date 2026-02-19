"""
follow_routes.py
----------------
Follow / unfollow system for Secret Platform.

Register in app.py:
    from follow_routes import register as register_follows
    register_follows(app)
"""

from flask import jsonify, request, session, render_template, redirect, url_for
from functools import wraps
from model import get_db
from notifications_routes import create_notification
from auth import get_avatar_url


# ─────────────────────────────────────────────
# DB init
# ─────────────────────────────────────────────
def init_follows_db():
    """Create the follows table if it doesn't exist."""
    db = get_db()
    db.execute("""
        CREATE TABLE IF NOT EXISTS follows (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            follower    TEXT NOT NULL,   -- identity of person who follows
            following   TEXT NOT NULL,   -- identity of person being followed
            created_at  TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(follower, following)
        )
    """)
    db.commit()


# ─────────────────────────────────────────────
# Public helper
# ─────────────────────────────────────────────
def get_follow_counts(identity):
    """Return (followers_count, following_count) for an identity."""
    db = get_db()
    followers = db.execute(
        "SELECT COUNT(*) FROM follows WHERE following = ?", (identity,)
    ).fetchone()[0]
    following = db.execute(
        "SELECT COUNT(*) FROM follows WHERE follower = ?", (identity,)
    ).fetchone()[0]
    return followers, following


def is_following(follower, following):
    """Return True if follower already follows following."""
    if not follower or not following:
        return False
    db = get_db()
    row = db.execute(
        "SELECT 1 FROM follows WHERE follower = ? AND following = ?",
        (follower, following)
    ).fetchone()
    return row is not None


# ─────────────────────────────────────────────
# Login guard
# ─────────────────────────────────────────────
def _login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('user'):
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return wrapper


# ─────────────────────────────────────────────
# API: POST /api/follow/<identity>
# ─────────────────────────────────────────────
@_login_required
def api_toggle_follow(identity):
    """Toggle follow/unfollow for the given identity. Returns JSON."""
    me = session['user']

    if me == identity:
        return jsonify({'error': 'You cannot follow yourself'}), 400

    db = get_db()

    existing = db.execute(
        "SELECT 1 FROM follows WHERE follower = ? AND following = ?",
        (me, identity)
    ).fetchone()

    if existing:
        # Unfollow
        db.execute(
            "DELETE FROM follows WHERE follower = ? AND following = ?",
            (me, identity)
        )
        db.commit()
        now_following = False
    else:
        # Follow
        db.execute(
            "INSERT OR IGNORE INTO follows (follower, following) VALUES (?, ?)",
            (me, identity)
        )
        db.commit()
        now_following = True

        # Send notification to the person being followed
        create_notification(
            recipient=identity,
            actor=me,
            notif_type='follow',
            message=f'{me} started following you 👥',
            link=f'/user/{identity}',
        )

    followers, following_count = get_follow_counts(identity)
    return jsonify({
        'success': True,
        'following': now_following,
        'followers_count': followers,
        'following_count': following_count,
    })


# ─────────────────────────────────────────────
# API: GET /api/follow-status/<identity>
# ─────────────────────────────────────────────
def api_follow_status(identity):
    """Check whether the current user follows this identity."""
    me = session.get('user')
    followers, following_count = get_follow_counts(identity)
    return jsonify({
        'following': is_following(me, identity),
        'followers_count': followers,
        'following_count': following_count,
        'is_self': me == identity,
    })


# ─────────────────────────────────────────────
# API: GET /api/followers/<identity>
# ─────────────────────────────────────────────
def api_followers(identity):
    """Return list of followers for an identity."""
    db = get_db()
    rows = db.execute(
        "SELECT follower, created_at FROM follows WHERE following = ? ORDER BY created_at DESC",
        (identity,)
    ).fetchall()
    me = session.get('user')
    data = [
        {
            'identity': r[0],
            'avatar_url': get_avatar_url(r[0]),
            'created_at': r[1],
            'you_follow': is_following(me, r[0]),
        }
        for r in rows
    ]
    return jsonify({'followers': data, 'count': len(data)})


# ─────────────────────────────────────────────
# API: GET /api/following/<identity>
# ─────────────────────────────────────────────
def api_following(identity):
    """Return list of users this identity follows."""
    db = get_db()
    rows = db.execute(
        "SELECT following, created_at FROM follows WHERE follower = ? ORDER BY created_at DESC",
        (identity,)
    ).fetchall()
    me = session.get('user')
    data = [
        {
            'identity': r[0],
            'avatar_url': get_avatar_url(r[0]),
            'created_at': r[1],
            'you_follow': is_following(me, r[0]),
        }
        for r in rows
    ]
    return jsonify({'following': data, 'count': len(data)})


# ─────────────────────────────────────────────
# Page: GET /user/<identity>  (public profile)
# ─────────────────────────────────────────────
def public_profile_page(identity):
    """Public profile page showing any user's secrets + follow stats."""
    db = get_db()

    # Check user exists
    user_row = db.execute(
        "SELECT identity FROM users WHERE identity = ?", (identity,)
    ).fetchone()
    if not user_row:
        return "User not found", 404

    me = session.get('user')
    followers, following_count = get_follow_counts(identity)
    already_following = is_following(me, identity)
    is_own_profile = (me == identity)

    # Recent secrets (public preview)
    secrets = db.execute(
        """SELECT id, unique_slug, title, post_type, timestamp, likes, comments
           FROM secrets WHERE posted_by = ?
           ORDER BY timestamp DESC LIMIT 20""",
        (identity,)
    ).fetchall()

    return render_template(
        'public_profile.html',
        profile_identity=identity,
        me=me,
        followers=followers,
        following_count=following_count,
        already_following=already_following,
        is_own_profile=is_own_profile,
        secrets=secrets,
    )


# ─────────────────────────────────────────────
# Register
# ─────────────────────────────────────────────
def register(app):
    with app.app_context():
        init_follows_db()

    app.add_url_rule(
        '/api/follow/<identity>',
        endpoint='api_toggle_follow',
        view_func=api_toggle_follow,
        methods=['POST'],
    )
    app.add_url_rule(
        '/api/follow-status/<identity>',
        endpoint='api_follow_status',
        view_func=api_follow_status,
        methods=['GET'],
    )
    app.add_url_rule(
        '/api/followers/<identity>',
        endpoint='api_followers',
        view_func=api_followers,
        methods=['GET'],
    )
    app.add_url_rule(
        '/api/following/<identity>',
        endpoint='api_following',
        view_func=api_following,
        methods=['GET'],
    )
    app.add_url_rule(
        '/user/<identity>',
        endpoint='public_profile',
        view_func=public_profile_page,
        methods=['GET'],
    )