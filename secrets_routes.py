from flask import render_template, request, redirect, url_for, session, flash
from model import get_db


def home():
    user_identity = session.get('user', None)
    return render_template('index.html', user_identity=user_identity)


def submit_secret():
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        category = request.form['category']
        posted_by = session.get('user', 'Anonymous')

        db = get_db()
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO secrets (title, description, category, posted_by, timestamp, likes, comments, hype)
            VALUES (?, ?, ?, ?, datetime('now'), 0, 0, 0)
        """, (title, description, category, posted_by))
        db.commit()

        return redirect(url_for('home'))

    return render_template('submit.html')


def get_secrets():
    page = int(request.args.get('page', 1))
    per_page = 20
    offset = (page - 1) * per_page
    category = request.args.get('category', None)

    db = get_db()
    cursor = db.cursor()

    if category:
        cursor.execute("""
            SELECT id, title, posted_by, category, timestamp
            FROM secrets
            WHERE category = ?
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
        """, (category, per_page, offset))
    else:
        cursor.execute("""
            SELECT id, title, posted_by, category, timestamp
            FROM secrets
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
        """, (per_page, offset))

    secrets = cursor.fetchall()

    return {"secrets": [
        {"id": s[0], "title": s[1], "posted_by": s[2], "category": s[3], "timestamp": s[4]}
        for s in secrets
    ]}


def secret_detail(secret_id):
    user_identity = session.get('user', 'Anonymous')
    
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT * FROM secrets WHERE id = ?", (secret_id,))
    secret = cursor.fetchone()
    
    cursor.execute("SELECT * FROM comments WHERE secret_id = ? ORDER BY timestamp DESC", (secret_id,))
    comments = cursor.fetchall()
    
    # Check if user has liked or hyped this secret
    cursor.execute("""
        SELECT interaction_type FROM user_interactions 
        WHERE user_identity = ? AND secret_id = ?
    """, (user_identity, secret_id))
    interactions = cursor.fetchall()
    
    has_liked = any(i[0] == 'like' for i in interactions)
    has_hyped = any(i[0] == 'hype' for i in interactions)
    
    return render_template("detail.html", secret=secret, comments=comments, 
                         has_liked=has_liked, has_hyped=has_hyped)


def like_secret(secret_id):
    user_identity = session.get('user', 'Anonymous')
    
    db = get_db()
    cursor = db.cursor()
    
    # Check if user already liked this secret
    cursor.execute("""
        SELECT id FROM user_interactions 
        WHERE user_identity = ? AND secret_id = ? AND interaction_type = 'like'
    """, (user_identity, secret_id))
    
    existing_like = cursor.fetchone()
    
    if existing_like:
        # User already liked, so unlike it
        cursor.execute("""
            DELETE FROM user_interactions 
            WHERE user_identity = ? AND secret_id = ? AND interaction_type = 'like'
        """, (user_identity, secret_id))
        cursor.execute("UPDATE secrets SET likes = CASE WHEN likes > 0 THEN likes - 1 ELSE 0 END WHERE id = ?", (secret_id,))
        flash('Like removed', 'info')
    else:
        # Add new like
        try:
            cursor.execute("""
                INSERT INTO user_interactions (user_identity, secret_id, interaction_type)
                VALUES (?, ?, 'like')
            """, (user_identity, secret_id))
            cursor.execute("UPDATE secrets SET likes = likes + 1 WHERE id = ?", (secret_id,))
            flash('Secret liked!', 'success')
        except:
            flash('You already liked this secret', 'error')
    
    db.commit()
    return redirect(url_for('secret_detail', secret_id=secret_id))


def hype_secret(secret_id):
    user_identity = session.get('user', 'Anonymous')
    
    db = get_db()
    cursor = db.cursor()
    
    # Check if user already hyped this secret
    cursor.execute("""
        SELECT id FROM user_interactions 
        WHERE user_identity = ? AND secret_id = ? AND interaction_type = 'hype'
    """, (user_identity, secret_id))
    
    existing_hype = cursor.fetchone()
    
    if existing_hype:
        # User already hyped, so remove hype
        cursor.execute("""
            DELETE FROM user_interactions 
            WHERE user_identity = ? AND secret_id = ? AND interaction_type = 'hype'
        """, (user_identity, secret_id))
        cursor.execute("UPDATE secrets SET hype = CASE WHEN hype > 0 THEN hype - 1 ELSE 0 END WHERE id = ?", (secret_id,))
        flash('Hype removed', 'info')
    else:
        # Add new hype
        try:
            cursor.execute("""
                INSERT INTO user_interactions (user_identity, secret_id, interaction_type)
                VALUES (?, ?, 'hype')
            """, (user_identity, secret_id))
            cursor.execute("UPDATE secrets SET hype = hype + 1 WHERE id = ?", (secret_id,))
            flash('Secret hyped!', 'success')
        except:
            flash('You already hyped this secret', 'error')
    
    db.commit()
    return redirect(url_for('secret_detail', secret_id=secret_id))


def add_comment(secret_id):
    content = request.form['content']
    posted_by = session.get('user', 'Anonymous')
    
    db = get_db()
    cursor = db.cursor()
    cursor.execute("INSERT INTO comments (secret_id, content, posted_by) VALUES (?, ?, ?)", 
                   (secret_id, content, posted_by))
    cursor.execute("UPDATE secrets SET comments = comments + 1 WHERE id = ?", (secret_id,))
    db.commit()
    return redirect(url_for('secret_detail', secret_id=secret_id))


def report_secret(secret_id):
    reason = request.form.get('reason', 'No reason provided')
    user_identity = session.get('user', 'Anonymous')
    
    db = get_db()
    cursor = db.cursor()
    
    # Get user id
    cursor.execute("SELECT id FROM users WHERE identity = ?", (user_identity,))
    user_row = cursor.fetchone()
    user_id = user_row[0] if user_row else 0
    
    cursor.execute("INSERT INTO reports (type, target_id, user_id, reason) VALUES (?, ?, ?, ?)", 
                   ('secret', secret_id, user_id, reason))
    db.commit()
    flash('Report submitted. Thank you for helping keep the community safe.', 'success')
    return redirect(url_for('secret_detail', secret_id=secret_id))


def report_comment(comment_id):
    reason = request.form.get('reason', 'No reason provided')
    user_identity = session.get('user', 'Anonymous')
    
    db = get_db()
    cursor = db.cursor()
    
    # Get user id
    cursor.execute("SELECT id FROM users WHERE identity = ?", (user_identity,))
    user_row = cursor.fetchone()
    user_id = user_row[0] if user_row else 0
    
    cursor.execute("INSERT INTO reports (type, target_id, user_id, reason) VALUES (?, ?, ?, ?)", 
                   ("comment", comment_id, user_id, reason))
    db.commit()
    flash('Comment reported successfully.', 'success')
    return redirect(url_for('secret_detail', secret_id=request.form.get('secret_id')))


def trending_data():
    page = int(request.args.get('page', 1))
    per_page = 20
    offset = (page - 1) * per_page

    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT id, title, likes, comments, hype, posted_by,
               (likes + comments + hype) / 3.0 AS avg_reach
        FROM secrets
        WHERE timestamp >= datetime('now', '-7 days')
        ORDER BY avg_reach DESC, timestamp DESC
        LIMIT ? OFFSET ?
    """, (per_page, offset))
    secrets = cursor.fetchall()

    return {"secrets": [
        {"id": s[0], "title": s[1], "likes": s[2], "comments": s[3],
         "hype": s[4], "posted_by": s[5], "avg_reach": round(s[6], 2)}
        for s in secrets
    ]}


def trending():
    return render_template("trending.html")


def category(cat):
    page = int(request.args.get('page', 1))
    per_page = 20
    offset = (page - 1) * per_page

    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT id, title, posted_by, category, timestamp
        FROM secrets
        WHERE category = ?
        ORDER BY timestamp DESC
        LIMIT ? OFFSET ?
    """, (cat, per_page, offset))
    secrets = cursor.fetchall()

    return {"secrets": [
        {"id": s[0], "title": s[1], "posted_by": s[2], "category": s[3], "timestamp": s[4]}
        for s in secrets
    ]}


def categories(cat):
    return render_template("category.html", category=cat)


def profile():
    user_identity = session.get('user', None)
    if not user_identity:
        return redirect(url_for('login'))

    page = int(request.args.get('page', 1))
    per_page = 20
    offset = (page - 1) * per_page

    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT id, title, category, timestamp
        FROM secrets
        WHERE posted_by = ?
        ORDER BY timestamp DESC
        LIMIT ? OFFSET ?
    """, (user_identity, per_page, offset))
    secrets = cursor.fetchall()

    return render_template("profile.html", user_identity=user_identity, secrets=secrets)


def profile_data():
    identity = request.args.get('identity') or session.get('user')
    if not identity:
        return {"error": "Unauthorized"}, 401

    if identity != session.get('user') and not session.get('admin'):
        return {"error": "Forbidden"}, 403

    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    offset = (page - 1) * per_page

    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT id, title, description, category, likes, comments, hype, posted_by, timestamp
        FROM secrets
        WHERE posted_by = ?
        ORDER BY timestamp DESC
        LIMIT ? OFFSET ?
    """, (identity, per_page, offset))
    rows = cursor.fetchall()

    return {"secrets": [
        {"id": r[0], "title": r[1], "description": r[2], "category": r[3],
         "likes": r[4], "comments": r[5], "hype": r[6], "posted_by": r[7],
         "timestamp": r[8]}
        for r in rows
    ]}


def register(app):
    app.add_url_rule('/', endpoint='home', view_func=home)
    app.add_url_rule('/submit', endpoint='submit_secret', view_func=submit_secret, methods=['GET', 'POST'])
    app.add_url_rule('/secrets', endpoint='get_secrets', view_func=get_secrets)
    app.add_url_rule('/secret/<int:secret_id>', endpoint='secret_detail', view_func=secret_detail)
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
    app.add_url_rule('/secrets', endpoint='secrets_list_dup', view_func=get_secrets)
    app.add_url_rule('/report_comment/<int:comment_id>', endpoint='report_comment', view_func=report_comment, methods=['POST'])