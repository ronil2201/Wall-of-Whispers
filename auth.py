from flask import render_template, request, redirect, url_for, session, jsonify
from model import get_db
from utils import generate_random_identity
import uuid

AVATAR_STYLES = ['adventurer', 'bottts', 'pixel-art', 'fun-emoji', 'lorelei', 'micah', 'notionists', 'open-peeps', 'personas', 'rings']
AVATAR_BGS = ['4ecdc4', 'ff6b6b', 'ffd93d', '1e3a5f', 'a8e6cf', 'ff8b94', 'c7ceea', 'ffeaa7']


def get_avatar_url(identity):
    """Return the DiceBear avatar URL for a given identity, using stored seed if available."""
    # Guard: convert Jinja Undefined / None / empty to a safe fallback
    if not identity or not isinstance(identity, str) or identity in ('Anonymous', 'anon'):
        return "https://api.dicebear.com/7.x/adventurer/svg?seed=anonymous&backgroundColor=cccccc"
    try:
        db = get_db()
        row = db.execute(
            "SELECT avatar_seed, avatar_style, avatar_bg FROM users WHERE identity = ?",
            (str(identity),)
        ).fetchone()
        if row and row[0]:
            seed, style, bg = row[0], row[1] or 'adventurer', row[2] or '4ecdc4'
        else:
            # Fallback: use identity string as seed (old behaviour, also for Anonymous posts)
            seed, style, bg = str(identity), 'adventurer', '4ecdc4'
    except Exception:
        seed, style, bg = str(identity), 'adventurer', '4ecdc4'
    return f"https://api.dicebear.com/7.x/{style}/svg?seed={seed}&backgroundColor={bg}"


def api_avatar(identity):
    """Return avatar URL for any identity as JSON."""
    return jsonify(url=get_avatar_url(identity))


def signup():
    if request.method == 'POST':
        identity = request.form['identity']
        password = request.form['password']

        db = get_db()
        cursor = db.cursor()
        
        # Check if identity already exists
        cursor.execute("SELECT id FROM users WHERE identity = ?", (identity,))
        if cursor.fetchone():
            return render_template('signup.html', identity=identity)
        
        try:
            import random
            avatar_seed = str(uuid.uuid4())[:12]
            avatar_style = random.choice(AVATAR_STYLES)
            avatar_bg = random.choice(AVATAR_BGS)
            cursor.execute(
                "INSERT INTO users (identity, password, avatar_seed, avatar_style, avatar_bg) VALUES (?, ?, ?, ?, ?)",
                (identity, password, avatar_seed, avatar_style, avatar_bg)
            )
            db.commit()
            session['user'] = identity
            return redirect(url_for('home'))
        except Exception as e:
            return render_template('signup.html', identity=generate_random_identity())

    identity = generate_random_identity()
    return render_template('signup.html', identity=identity)


def login():
    if request.method == 'POST':
        identity = request.form['identity']
        password = request.form['password']

        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT identity, password FROM users WHERE identity=? AND password=?", (identity, password))
        user = cursor.fetchone()

        if user:
            session['user'] = user[0]
            return redirect(url_for('home'))
        else:
            return render_template('login.html', identity=identity)

    return render_template('login.html')


def new_identity():
    """API endpoint — returns a freshly generated identity as JSON."""
    return jsonify(identity=generate_random_identity())


def logout():
    session.pop('user', None)
    return redirect(url_for('home'))


def register(app):
    app.add_url_rule('/signup', endpoint='signup', view_func=signup, methods=['GET', 'POST'])
    app.add_url_rule('/login', endpoint='login', view_func=login, methods=['GET', 'POST'])
    app.add_url_rule('/logout', endpoint='logout', view_func=logout)
    app.add_url_rule('/api/new-identity', endpoint='new_identity', view_func=new_identity)
    app.add_url_rule('/api/avatar/<identity>', endpoint='api_avatar', view_func=api_avatar)