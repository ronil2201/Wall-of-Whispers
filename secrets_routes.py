from flask import render_template, request, redirect, url_for, session, jsonify
from model import get_db
from functools import wraps
from notifications_routes import create_notification
from auth import get_avatar_url
import os, uuid
from werkzeug.utils import secure_filename

# ── Media upload config ──────────────────────────────────────────
UPLOAD_FOLDER   = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
ALLOWED_IMAGES  = {'image/jpeg', 'image/png', 'image/gif', 'image/webp'}
ALLOWED_VIDEOS  = {'video/mp4', 'video/webm', 'video/quicktime', 'video/x-msvideo'}
ALLOWED_AUDIOS  = {'audio/mpeg', 'audio/mp4', 'audio/ogg', 'audio/wav', 'audio/webm'}
MAX_PHOTO_SIZE  = 10 * 1024 * 1024   # 10 MB per photo
MAX_VIDEO_SIZE  = 100 * 1024 * 1024  # 100 MB
MAX_AUDIO_SIZE  = 50 * 1024 * 1024   # 50 MB
MAX_PHOTOS      = 10

def _ensure_upload_dir():
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def _save_file(file_obj, subfolder, allowed_types, max_size):
    """Save a FileStorage object; return relative URL or raise ValueError."""
    if not file_obj or not file_obj.filename:
        return None
    mime = file_obj.mimetype or ''
    if mime not in allowed_types:
        raise ValueError(f'Unsupported file type: {mime}')
    data = file_obj.read()
    if len(data) > max_size:
        raise ValueError(f'File too large ({len(data)//1024//1024} MB)')
    ext  = os.path.splitext(secure_filename(file_obj.filename))[1].lower()
    name = str(uuid.uuid4()) + ext
    dest = os.path.join(UPLOAD_FOLDER, subfolder)
    os.makedirs(dest, exist_ok=True)
    with open(os.path.join(dest, name), 'wb') as f:
        f.write(data)
    return f'/static/uploads/{subfolder}/{name}'


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('user'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper


def home():
    user_identity = session.get('user', None)
    return render_template('index.html', user_identity=user_identity)


@login_required
def submit_secret():
    if request.method == 'POST':
        _ensure_upload_dir()

        title       = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        post_type   = request.form.get('post_type', '').strip()
        hashtags    = request.form.get('hashtags', '')
        posted_by   = session.get('user', 'Anonymous')

        # New settings flags (checkboxes are absent when unchecked)
        allow_comments  = 1 if request.form.get('allow_comments')  else 0
        allow_reactions = 1 if request.form.get('allow_reactions') else 0
        post_as_anon    = 1 if request.form.get('post_as_anon')    else 0
        is_sensitive    = 1 if request.form.get('is_sensitive')     else 0

        # Display name respects anonymity toggle
        display_name = 'Anonymous' if post_as_anon else posted_by

        unique_slug = str(uuid.uuid4())[:8]

        # ── Media uploads ─────────────────────────────
        photo_urls = []
        video_url  = None
        audio_url  = None

        # Photos (may be multiple)
        photo_files = request.files.getlist('photos')
        for photo in photo_files[:MAX_PHOTOS]:
            if photo and photo.filename:
                try:
                    url = _save_file(photo, 'photos', ALLOWED_IMAGES, MAX_PHOTO_SIZE)
                    if url:
                        photo_urls.append(url)
                except (ValueError, Exception):
                    pass  # Skip invalid files silently

        # Video
        video_file = request.files.get('video')
        if video_file and video_file.filename:
            try:
                video_url = _save_file(video_file, 'videos', ALLOWED_VIDEOS, MAX_VIDEO_SIZE)
            except (ValueError, Exception):
                pass

        # Audio
        audio_file = request.files.get('audio')
        if audio_file and audio_file.filename:
            try:
                audio_url = _save_file(audio_file, 'audio', ALLOWED_AUDIOS, MAX_AUDIO_SIZE)
            except (ValueError, Exception):
                pass

        import json as _json
        media_json = _json.dumps({
            'photos': photo_urls,
            'video':  video_url,
            'audio':  audio_url,
        }) if (photo_urls or video_url or audio_url) else None

        # ── DB insert ─────────────────────────────────
        db = get_db()
        cursor = db.cursor()

        # Ensure new columns exist (safe migration)
        for col_def in [
            "allow_comments  INTEGER DEFAULT 1",
            "allow_reactions INTEGER DEFAULT 1",
            "is_sensitive    INTEGER DEFAULT 0",
            "media_json      TEXT",
        ]:
            col_name = col_def.split()[0]
            try:
                cursor.execute(f"ALTER TABLE secrets ADD COLUMN {col_def}")
            except Exception:
                pass  # already exists

        cursor.execute("""
            INSERT INTO secrets
                (unique_slug, title, description, post_type, hashtags, posted_by,
                 timestamp, likes, comments, hype,
                 allow_comments, allow_reactions, is_sensitive, media_json)
            VALUES (?, ?, ?, ?, ?, ?, datetime('now'), 0, 0, 0, ?, ?, ?, ?)
        """, (unique_slug, title, description, post_type, hashtags, display_name,
              allow_comments, allow_reactions, is_sensitive, media_json))

        secret_id = cursor.lastrowid

        if hashtags:
            tag_list = [tag.strip() for tag in hashtags.split(',') if tag.strip()]
            for tag in tag_list:
                try:
                    cursor.execute("INSERT INTO hashtags (tag, secret_id) VALUES (?, ?)", (tag, secret_id))
                except Exception:
                    pass

        db.commit()
        return redirect(url_for('home'))

    return render_template('submit.html')


def get_secrets():
    page      = int(request.args.get('page', 1))
    per_page  = 20
    offset    = (page - 1) * per_page
    post_type = request.args.get('post_type', None)
    hashtag   = request.args.get('hashtag',   None)
    following = request.args.get('following',  None)

    db = get_db()
    cursor = db.cursor()

    # Ensure follows table exists (safe migration)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS follows (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            follower  TEXT NOT NULL,
            following TEXT NOT NULL,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(follower, following)
        )
    """)

    # JOIN reactions table to get live counts (not stale denorm columns)
    query = """
        SELECT
            s.id, s.unique_slug, s.title, s.posted_by, s.post_type, s.timestamp, s.hashtags,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'love'    THEN 1 ELSE 0 END), 0) AS love_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'laugh'   THEN 1 ELSE 0 END), 0) AS laugh_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'wow'     THEN 1 ELSE 0 END), 0) AS wow_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'sad'     THEN 1 ELSE 0 END), 0) AS sad_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'angry'   THEN 1 ELSE 0 END), 0) AS angry_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'support' THEN 1 ELSE 0 END), 0) AS support_count,
            COALESCE(s.allow_comments,  1) AS allow_comments,
            COALESCE(s.allow_reactions, 1) AS allow_reactions,
            COALESCE(s.is_sensitive,    0) AS is_sensitive,
            COALESCE(s.media_json,     '') AS media_json
        FROM secrets s
        LEFT JOIN reactions r ON s.id = r.secret_id
        WHERE 1=1
    """
    params = []

    if following == '1':
        user_identity = session.get('user')
        if not user_identity:
            return jsonify({"secrets": []})
        query += " AND s.posted_by IN (SELECT following FROM follows WHERE follower = ?)"
        params.append(user_identity)

    if post_type:
        query += " AND s.post_type = ?"
        params.append(post_type)

    if hashtag:
        query += " AND s.id IN (SELECT secret_id FROM hashtags WHERE tag = ?)"
        params.append(hashtag)

    query += """
        GROUP BY s.id, s.unique_slug, s.title, s.posted_by, s.post_type,
                 s.timestamp, s.hashtags, s.allow_comments, s.allow_reactions,
                 s.is_sensitive, s.media_json
        ORDER BY s.timestamp DESC LIMIT ? OFFSET ?
    """
    params.extend([per_page, offset])

    cursor.execute(query, params)
    rows = cursor.fetchall()

    import json as _j
    return jsonify({"secrets": [
        {
            "id":        s[0],
            "slug":      s[1],
            "title":     s[2],
            "posted_by": s[3],
            "avatar_url": get_avatar_url(s[3]),
            "post_type": s[4],
            "timestamp": s[5],
            "hashtags":  s[6] if s[6] else None,
            "reactions": {
                "love":    s[7],
                "laugh":   s[8],
                "wow":     s[9],
                "sad":     s[10],
                "angry":   s[11],
                "support": s[12],
            },
            "allow_comments":  s[13],
            "allow_reactions": s[14],
            "is_sensitive":    s[15],
            "media": _j.loads(s[16]) if s[16] else None,
        }
        for s in rows
    ]})


def secret_detail(secret_slug):
    user_identity = session.get('user', 'Anonymous')

    db = get_db()
    cursor = db.cursor()

    # Ensure new columns exist before querying
    for col_def in [
        "allow_comments  INTEGER DEFAULT 1",
        "allow_reactions INTEGER DEFAULT 1",
        "is_sensitive    INTEGER DEFAULT 0",
        "media_json      TEXT",
    ]:
        try:
            cursor.execute(f"ALTER TABLE secrets ADD COLUMN {col_def}")
            db.commit()
        except Exception:
            pass

    cursor.execute("""
        SELECT id, unique_slug, title, description, likes, comments, posted_by,
               post_type, hashtags, hype, reactions_love, reactions_laugh, reactions_wow,
               reactions_sad, reactions_angry, reactions_support, timestamp,
               COALESCE(is_sensitive, 0)    as is_sensitive,
               COALESCE(media_json, '')      as media_json,
               COALESCE(allow_reactions, 1) as allow_reactions,
               COALESCE(allow_comments, 1)  as allow_comments
        FROM secrets WHERE unique_slug = ?
    """, (secret_slug,))
    secret = cursor.fetchone()

    if not secret:
        return "Secret not found", 404

    secret_id = secret[0]

    cursor.execute("SELECT * FROM comments WHERE secret_id = ? ORDER BY timestamp DESC", (secret_id,))
    comments = cursor.fetchall()

    try:
        cursor.execute("""
            SELECT reaction_type FROM reactions
            WHERE user_identity = ? AND secret_id = ?
        """, (user_identity, secret_id))
        user_reactions = [r[0] for r in cursor.fetchall()]
    except Exception:
        user_reactions = []

    try:
        cursor.execute("""
            SELECT reaction_type, COUNT(*) as count
            FROM reactions
            WHERE secret_id = ?
            GROUP BY reaction_type
        """, (secret_id,))
        reaction_counts = {r[0]: r[1] for r in cursor.fetchall()}
    except Exception:
        reaction_counts = {}

    try:
        cursor.execute("""
            SELECT id FROM bookmarks
            WHERE user_identity = ? AND secret_id = ?
        """, (user_identity, secret_id))
        is_bookmarked = cursor.fetchone() is not None
    except Exception:
        is_bookmarked = False

    return render_template("detail.html", secret=secret, comments=comments,
                           user_reactions=user_reactions,
                           reaction_counts=reaction_counts,
                           is_bookmarked=is_bookmarked)


@login_required
def toggle_reaction(secret_id, reaction_type):
    user_identity = session.get('user', 'Anonymous')

    valid_reactions = ['love', 'laugh', 'wow', 'sad', 'angry', 'support']
    is_custom_emoji = reaction_type.startswith('emoji_') and len(reaction_type) > 6
    if reaction_type not in valid_reactions and not is_custom_emoji:
        return jsonify({"error": "Invalid reaction type"}), 400

    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT id FROM reactions
        WHERE user_identity = ? AND secret_id = ? AND reaction_type = ?
    """, (user_identity, secret_id, reaction_type))
    existing = cursor.fetchone()

    if existing:
        cursor.execute("""
            DELETE FROM reactions
            WHERE user_identity = ? AND secret_id = ? AND reaction_type = ?
        """, (user_identity, secret_id, reaction_type))
        action = 'removed'
    else:
        cursor.execute("""
            INSERT OR IGNORE INTO reactions (user_identity, secret_id, reaction_type)
            VALUES (?, ?, ?)
        """, (user_identity, secret_id, reaction_type))
        action = 'added'

        cursor.execute("SELECT posted_by, title, unique_slug FROM secrets WHERE id = ?", (secret_id,))
        secret_data = cursor.fetchone()
        if secret_data:
            secret_owner = secret_data[0]
            secret_title = secret_data[1]
            secret_slug = secret_data[2]

            emoji_map = {
                'love': '❤️', 'laugh': '😂', 'wow': '😮',
                'sad': '😢', 'angry': '😠', 'support': '🤗'
            }
            emoji = emoji_map.get(reaction_type, '👍')

            create_notification(
                recipient=secret_owner,
                actor=user_identity,
                notif_type='reaction',
                message=f'{user_identity} reacted {emoji} to your secret',
                secret_id=secret_id,
                secret_title=secret_title[:50] + '...' if len(secret_title) > 50 else secret_title,
                link=url_for('secret_detail', secret_slug=secret_slug)
            )

    db.commit()

    cursor.execute("""
        SELECT reaction_type, COUNT(*) FROM reactions
        WHERE secret_id = ? GROUP BY reaction_type
    """, (secret_id,))
    counts = {r[0]: r[1] for r in cursor.fetchall()}

    return jsonify({
        "success": True,
        "action": action,
        "reaction_type": reaction_type,
        "counts": counts
    })


def like_secret(secret_id):
    return toggle_reaction(secret_id, 'love')


def hype_secret(secret_id):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("UPDATE secrets SET hype = hype + 1 WHERE id = ?", (secret_id,))
    cursor.execute("SELECT hype FROM secrets WHERE id = ?", (secret_id,))
    hype = cursor.fetchone()
    db.commit()
    return jsonify({"success": True, "hype": hype[0] if hype else 0})


@login_required
def add_comment(secret_id):
    content = request.form.get('content')
    posted_by = session.get('user', 'Anonymous')

    db = get_db()
    cursor = db.cursor()

    # Respect the allow_comments flag
    cursor.execute("SELECT allow_comments FROM secrets WHERE id = ?", (secret_id,))
    row = cursor.fetchone()
    if row is not None:
        try:
            if row[0] == 0:
                return jsonify({'error': 'Comments are disabled on this post'}), 403
        except Exception:
            pass  # column may not exist on old rows — allow by default

    cursor.execute("""
        INSERT INTO comments (secret_id, content, posted_by, timestamp)
        VALUES (?, ?, ?, datetime('now'))
    """, (secret_id, content, posted_by))

    cursor.execute("UPDATE secrets SET comments = comments + 1 WHERE id = ?", (secret_id,))

    cursor.execute("SELECT posted_by, title, unique_slug FROM secrets WHERE id = ?", (secret_id,))
    secret_data = cursor.fetchone()
    if secret_data:
        secret_owner = secret_data[0]
        secret_title = secret_data[1]
        secret_slug = secret_data[2]

        create_notification(
            recipient=secret_owner,
            actor=posted_by,
            notif_type='comment',
            message=f'{posted_by} commented on your secret',
            secret_id=secret_id,
            secret_title=secret_title[:50] + '...' if len(secret_title) > 50 else secret_title,
            link=url_for('secret_detail', secret_slug=secret_slug) + '#comments'
        )

    db.commit()
    return jsonify({"success": True})


def report_secret(secret_id):
    user_id = session.get('user_id', 0)
    reason = request.form.get('reason', 'No reason provided')

    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        INSERT INTO reports (type, target_id, user_id, reason, timestamp, status)
        VALUES ('secret', ?, ?, ?, datetime('now'), 'pending')
    """, (secret_id, user_id, reason))
    db.commit()
    return jsonify({"success": True})


def report_comment(comment_id):
    user_id = session.get('user_id', 0)
    reason = request.form.get('reason', 'No reason provided')

    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        INSERT INTO reports (type, target_id, user_id, reason, timestamp, status)
        VALUES ('comment', ?, ?, ?, datetime('now'), 'pending')
    """, (comment_id, user_id, reason))
    db.commit()
    return jsonify({"success": True})


def trending_data():
    page = int(request.args.get('page', 1))
    per_page = 20
    offset = (page - 1) * per_page

    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT
            s.id, s.unique_slug, s.title, s.description, s.post_type, s.comments,
            s.posted_by, s.timestamp, s.hashtags,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'love' THEN 1 ELSE 0 END), 0) as love_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'laugh' THEN 1 ELSE 0 END), 0) as laugh_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'wow' THEN 1 ELSE 0 END), 0) as wow_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'sad' THEN 1 ELSE 0 END), 0) as sad_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'angry' THEN 1 ELSE 0 END), 0) as angry_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'support' THEN 1 ELSE 0 END), 0) as support_count,
            COALESCE(SUM(CASE WHEN r.reaction_type NOT IN ('love','laugh','wow','sad','angry','support') AND r.reaction_type IS NOT NULL THEN 1 ELSE 0 END), 0) as emoji_count,
            (COALESCE(SUM(CASE WHEN r.reaction_type IN ('love', 'laugh', 'wow', 'support') THEN 1 ELSE 0 END), 0) * 3 +
             COALESCE(SUM(CASE WHEN r.reaction_type NOT IN ('love','laugh','wow','sad','angry','support') AND r.reaction_type IS NOT NULL THEN 1 ELSE 0 END), 0) * 3 +
             COALESCE(s.comments, 0) * 2) as engagement_score
        FROM secrets s
        LEFT JOIN reactions r ON s.id = r.secret_id
        GROUP BY s.id, s.unique_slug, s.title, s.description, s.post_type, s.comments,
                 s.posted_by, s.timestamp, s.hashtags
        ORDER BY engagement_score DESC, s.timestamp DESC
        LIMIT ? OFFSET ?
    """, (per_page, offset))
    rows = cursor.fetchall()

    secrets = []
    for r in rows:
        total_reactions = r[9] + r[10] + r[11] + r[12] + r[13] + r[14] + r[15]
        avg_reach = round((total_reactions * 3 + (r[5] or 0) * 2) / max(1, 1), 1)
        secrets.append({
            "id": r[0],
            "slug": r[1],
            "title": r[2],
            "description": r[3],
            "post_type": r[4],
            "comments": r[5],
            "posted_by": r[6],
            "avatar_url": get_avatar_url(r[6]),
            "timestamp": r[7],
            "hashtags": r[8] if r[8] else None,
            "avg_reach": avg_reach,
            "reactions": {
                "love": r[9], "laugh": r[10], "wow": r[11],
                "sad": r[12], "angry": r[13], "support": r[14],
                "emoji": r[15]
            }
        })

    return jsonify({"secrets": secrets})


def trending():
    return render_template('trending.html')


def category(cat):
    # Redirect old category URLs to post_type filter on home
    return redirect(url_for('home') + f'?post_type={cat}')


def categories(cat):
    return redirect(url_for('home') + f'?post_type={cat}')


def profile():
    user_identity = session.get('user', '')
    return render_template('profile.html', user_identity=user_identity)


@login_required
def profile_data():
    identity = session.get('user', 'Anonymous')
    page = request.args.get('page', 1, type=int)
    per_page = 10
    offset = (page - 1) * per_page

    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT
            s.id, s.unique_slug, s.title, s.description, s.post_type, s.comments,
            s.posted_by, s.timestamp, s.hashtags,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'love' THEN 1 ELSE 0 END), 0) as love_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'laugh' THEN 1 ELSE 0 END), 0) as laugh_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'wow' THEN 1 ELSE 0 END), 0) as wow_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'sad' THEN 1 ELSE 0 END), 0) as sad_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'angry' THEN 1 ELSE 0 END), 0) as angry_count,
            COALESCE(SUM(CASE WHEN r.reaction_type = 'support' THEN 1 ELSE 0 END), 0) as support_count,
            COALESCE(s.allow_comments, 1)  as allow_comments,
            COALESCE(s.allow_reactions, 1) as allow_reactions,
            COALESCE(s.is_sensitive, 0)    as is_sensitive,
            COALESCE(s.media_json, '')      as media_json
        FROM secrets s
        LEFT JOIN reactions r ON s.id = r.secret_id
        WHERE s.posted_by = ?
        GROUP BY s.id, s.unique_slug, s.title, s.description, s.post_type, s.comments,
                 s.posted_by, s.timestamp, s.hashtags
        ORDER BY s.timestamp DESC
        LIMIT ? OFFSET ?
    """, (identity, per_page, offset))
    rows = cursor.fetchall()

    import json as _j
    return jsonify({"secrets": [
        {
            "id": r[0],
            "slug": r[1],
            "title": r[2],
            "description": r[3],
            "post_type": r[4],
            "comments": r[5],
            "posted_by": r[6],
            "avatar_url": get_avatar_url(r[6]),
            "timestamp": r[7],
            "hashtags": r[8] if r[8] else None,
            "reactions": {
                "love": r[9], "laugh": r[10], "wow": r[11],
                "sad": r[12], "angry": r[13], "support": r[14]
            },
            "allow_comments":  r[15],
            "allow_reactions": r[16],
            "is_sensitive":    r[17],
            "media": _j.loads(r[18]) if (r[18]) else None,
        }
        for r in rows
    ]})


def get_popular_hashtags():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT tag, COUNT(*) as count
        FROM hashtags
        GROUP BY tag
        ORDER BY count DESC
        LIMIT 20
    """)
    tags = cursor.fetchall()
    return jsonify({"hashtags": [{"tag": t[0], "count": t[1]} for t in tags]})


def get_reactions_stats():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT
            SUM(reactions_love) as love,
            SUM(reactions_laugh) as laugh,
            SUM(reactions_wow) as wow,
            SUM(reactions_sad) as sad,
            SUM(reactions_angry) as angry,
            SUM(reactions_support) as support
        FROM secrets
    """)
    stats = cursor.fetchone()
    return jsonify({
        "reactions": {
            "love": stats[0] or 0, "laugh": stats[1] or 0, "wow": stats[2] or 0,
            "sad": stats[3] or 0, "angry": stats[4] or 0, "support": stats[5] or 0
        }
    })


@login_required
def toggle_bookmark(secret_id):
    user_identity = session.get('user', 'Anonymous')
    db = get_db()
    cursor = db.cursor()

    cursor.execute("""
        SELECT id FROM bookmarks WHERE user_identity = ? AND secret_id = ?
    """, (user_identity, secret_id))
    existing = cursor.fetchone()

    if existing:
        cursor.execute("DELETE FROM bookmarks WHERE user_identity = ? AND secret_id = ?",
                       (user_identity, secret_id))
        bookmarked = False
    else:
        cursor.execute("INSERT OR IGNORE INTO bookmarks (user_identity, secret_id) VALUES (?, ?)",
                       (user_identity, secret_id))
        bookmarked = True

    db.commit()
    return jsonify({"success": True, "bookmarked": bookmarked})


@login_required
def delete_secret(secret_id):
    user_identity = session.get('user', 'Anonymous')
    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT posted_by FROM secrets WHERE id = ?", (secret_id,))
    secret = cursor.fetchone()

    if not secret:
        return jsonify({"success": False, "error": "Secret not found"}), 404

    if secret[0] != user_identity and not session.get('admin'):
        return jsonify({"success": False, "error": "Unauthorized"}), 403

    cursor.execute("DELETE FROM secrets WHERE id = ?", (secret_id,))
    db.commit()
    return jsonify({"success": True, "message": "Secret deleted successfully"})


@login_required
def bookmarks_data():
    user_identity = session.get('user', 'Anonymous')
    page = request.args.get('page', 1, type=int)
    per_page = 10
    offset = (page - 1) * per_page

    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT s.id, s.unique_slug, s.title, s.description, s.post_type, s.posted_by,
               s.timestamp, s.comments, b.created_at
        FROM bookmarks b
        JOIN secrets s ON b.secret_id = s.id
        WHERE b.user_identity = ?
        ORDER BY b.created_at DESC
        LIMIT ? OFFSET ?
    """, (user_identity, per_page, offset))
    rows = cursor.fetchall()

    results = []
    for r in rows:
        results.append({
            "id": r[0], "slug": r[1], "title": r[2], "description": r[3],
            "post_type": r[4], "posted_by": r[5],
            "avatar_url": get_avatar_url(r[5]),
            "timestamp": r[6], "comments": r[7],
            "bookmarked_at": r[8]
        })
    return jsonify({"bookmarks": results, "page": page, "has_more": len(rows) == per_page})


def _safe_parse_dt(value):
    """Parse a datetime string safely, returning None if value is falsy or unparseable."""
    from datetime import datetime
    if not value:
        return None
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d %H:%M:%S.%f'):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            continue
    return None


def _filter_format_time(value):
    """Jinja filter: format a timestamp string as 'Jan 1, 2024 · 3:45 PM'. None-safe."""
    dt = _safe_parse_dt(value)
    if dt is None:
        return '—'
    # %-d / %-I are Linux-only; use lstrip('0') for cross-platform zero-stripping
    day  = dt.strftime('%d').lstrip('0') or '0'
    hour = dt.strftime('%I').lstrip('0') or '12'
    return dt.strftime(f'%b {day}, %Y · {hour}:%M %p')


def _filter_relative_time(value):
    """Jinja filter: return a relative time string like '2 hours ago'. None-safe."""
    from datetime import datetime, timezone
    dt = _safe_parse_dt(value)
    if dt is None:
        return '—'
    now = datetime.utcnow()
    diff = now - dt
    seconds = int(diff.total_seconds())
    if seconds < 60:
        return 'just now'
    elif seconds < 3600:
        m = seconds // 60
        return f'{m} minute{"s" if m != 1 else ""} ago'
    elif seconds < 86400:
        h = seconds // 3600
        return f'{h} hour{"s" if h != 1 else ""} ago'
    elif seconds < 604800:
        d = seconds // 86400
        return f'{d} day{"s" if d != 1 else ""} ago'
    elif seconds < 2592000:
        w = seconds // 604800
        return f'{w} week{"s" if w != 1 else ""} ago'
    elif seconds < 31536000:
        mo = seconds // 2592000
        return f'{mo} month{"s" if mo != 1 else ""} ago'
    else:
        y = seconds // 31536000
        return f'{y} year{"s" if y != 1 else ""} ago'


def register(app):
    # Register None-safe Jinja filters (override any previously registered versions)
    app.jinja_env.filters['format_time'] = _filter_format_time
    app.jinja_env.filters['relative_time'] = _filter_relative_time

    app.add_url_rule('/', endpoint='home', view_func=home)
    app.add_url_rule('/submit', endpoint='submit_secret', view_func=submit_secret, methods=['GET', 'POST'])
    app.add_url_rule('/secrets', endpoint='get_secrets', view_func=get_secrets)
    app.add_url_rule('/secret/<string:secret_slug>', endpoint='secret_detail', view_func=secret_detail)

    app.add_url_rule('/reaction/<int:secret_id>/<reaction_type>',
                     endpoint='toggle_reaction',
                     view_func=toggle_reaction,
                     methods=['POST'])

    # Legacy endpoints
    app.add_url_rule('/like/<int:secret_id>', endpoint='like_secret', view_func=like_secret)
    app.add_url_rule('/hype/<int:secret_id>', endpoint='hype_secret', view_func=hype_secret)

    app.add_url_rule('/comment/<int:secret_id>', endpoint='add_comment', view_func=add_comment, methods=['POST'])
    app.add_url_rule('/report_secret/<int:secret_id>', endpoint='report_secret', view_func=report_secret, methods=['POST'])
    app.add_url_rule('/trending_data', endpoint='trending_data', view_func=trending_data)
    app.add_url_rule('/trending', endpoint='trending', view_func=trending)
    app.add_url_rule('/category/<cat>', endpoint='category', view_func=category)
    app.add_url_rule('/categories/<cat>', endpoint='categories', view_func=categories)
    app.add_url_rule('/profile', endpoint='profile', view_func=profile)
    app.add_url_rule('/profile_data', endpoint='profile_data', view_func=profile_data)
    app.add_url_rule('/report_comment/<int:comment_id>', endpoint='report_comment', view_func=report_comment, methods=['POST'])

    app.add_url_rule('/api/popular_hashtags', endpoint='popular_hashtags', view_func=get_popular_hashtags)
    app.add_url_rule('/api/reactions_stats', endpoint='reactions_stats', view_func=get_reactions_stats)

    app.add_url_rule('/bookmark/<int:secret_id>', endpoint='toggle_bookmark', view_func=toggle_bookmark, methods=['POST'])
    app.add_url_rule('/bookmarks_data', endpoint='bookmarks_data', view_func=bookmarks_data)
    app.add_url_rule('/delete_user_secret/<int:secret_id>', endpoint='delete_user_secret', view_func=delete_secret, methods=['POST'])