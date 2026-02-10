from flask import render_template, request, redirect, url_for, session, flash
from functools import wraps
from model import get_db
import os


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('admin'):
            flash('Please login to access the admin dashboard.', 'error')
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return wrapper


def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Get admin credentials from environment variables (more secure)
        admin_username = os.environ.get("ADMIN_USERNAME", "admin")
        admin_password = os.environ.get("ADMIN_PASSWORD", "TheWebLogics")
        
        if username == admin_username and password == admin_password:
            session['admin'] = True
            flash('Welcome to Admin Dashboard!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            # Provide specific error messages
            if username != admin_username:
                flash('Invalid username. Please try again.', 'error')
            else:
                flash('Incorrect password. Please try again.', 'error')
            return render_template("admin_login.html", username=username)
    return render_template("admin_login.html")


def admin_logout():
    session.pop('admin', None)
    flash('You have been logged out from admin panel.', 'info')
    return redirect(url_for('home'))


@admin_required
def admin_dashboard():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT id, identity FROM users ORDER BY id DESC")
    users = cursor.fetchall()

    # Check which schema we're using
    cursor.execute("PRAGMA table_info(reports)")
    columns = [col[1] for col in cursor.fetchall()]
    
    if 'type' in columns:
        # New schema - Fixed query to handle both secret and comment reports
        cursor.execute('''
            SELECT 
                reports.id, 
                reports.target_id, 
                reports.reason, 
                reports.timestamp,
                reports.type,
                CASE 
                    WHEN reports.type = 'secret' THEN secrets.title
                    WHEN reports.type = 'comment' THEN 'Comment: ' || SUBSTR(comments.content, 1, 50) || '...'
                    ELSE 'Unknown'
                END as display_title,
                CASE
                    WHEN reports.type = 'secret' THEN secrets.description
                    WHEN reports.type = 'comment' THEN comments.content
                    ELSE NULL
                END as display_content,
                CASE
                    WHEN reports.type = 'comment' THEN comments.secret_id
                    ELSE NULL
                END as parent_secret_id
            FROM reports
            LEFT JOIN secrets ON reports.target_id = secrets.id AND reports.type = 'secret'
            LEFT JOIN comments ON reports.target_id = comments.id AND reports.type = 'comment'
            ORDER BY reports.timestamp DESC
        ''')
    else:
        # Old schema
        cursor.execute('''
            SELECT reports.id, reports.secret_id, reports.reason, reports.timestamp,
                   secrets.title, secrets.description
            FROM reports
            LEFT JOIN secrets ON reports.secret_id = secrets.id
            ORDER BY reports.timestamp DESC
        ''')
    
    reports = cursor.fetchall()

    return render_template('admin_dashboard.html', users=users, reports=reports)


@admin_required
def admin_user_secrets(identity):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT id, title, category, timestamp
        FROM secrets
        WHERE posted_by = ?
        ORDER BY timestamp DESC
    """, (identity,))
    secrets = cursor.fetchall()
    return render_template('admin_user_secret.html', identity=identity, secrets=secrets)


@admin_required
def dismiss_report(report_id):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("DELETE FROM reports WHERE id = ?", (report_id,))
    db.commit()
    flash('Report dismissed successfully.', 'success')
    return redirect(url_for('admin_dashboard'))


@admin_required
def delete_secret(secret_id):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("DELETE FROM secrets WHERE id = ?", (secret_id,))
    cursor.execute("DELETE FROM comments WHERE secret_id = ?", (secret_id,))
    cursor.execute("DELETE FROM reports WHERE target_id = ? AND type = 'secret'", (secret_id,))
    db.commit()
    flash('Secret and all related data deleted successfully.', 'success')
    return redirect(url_for('admin_dashboard'))


@admin_required
def delete_comment(comment_id):
    db = get_db()
    cursor = db.cursor()
    
    # Get the secret_id before deletion (for decrementing count)
    cursor.execute("SELECT secret_id FROM comments WHERE id = ?", (comment_id,))
    result = cursor.fetchone()
    
    if result:
        secret_id = result[0]
        
        # Delete the comment
        cursor.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
        
        # Delete related reports
        cursor.execute("DELETE FROM reports WHERE target_id = ? AND type = 'comment'", (comment_id,))
        
        # Decrement comment count on the secret
        cursor.execute("UPDATE secrets SET comments = CASE WHEN comments > 0 THEN comments - 1 ELSE 0 END WHERE id = ?", (secret_id,))
        
        db.commit()
        flash('Comment deleted successfully.', 'success')
    else:
        flash('Comment not found.', 'error')
    
    return redirect(url_for('admin_dashboard'))


def register(app):
    app.add_url_rule('/admin/login', endpoint='admin_login', view_func=admin_login, methods=['GET', 'POST'])
    app.add_url_rule('/admin/logout', endpoint='admin_logout', view_func=admin_logout)
    app.add_url_rule('/admin', endpoint='admin_dashboard', view_func=admin_dashboard)
    app.add_url_rule('/admin/user/<identity>', endpoint='admin_user_secrets', view_func=admin_user_secrets)
    app.add_url_rule('/admin/dismiss/<int:report_id>', endpoint='dismiss_report', view_func=dismiss_report)
    app.add_url_rule('/admin/delete/<int:secret_id>', endpoint='delete_secret', view_func=delete_secret)
    app.add_url_rule('/admin/delete_comment/<int:comment_id>', endpoint='delete_comment', view_func=delete_comment)