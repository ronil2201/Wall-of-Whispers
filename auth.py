from flask import render_template, request, redirect, url_for, session, flash
from model import get_db
from utils import generate_random_identity


def signup():
    if request.method == 'POST':
        identity = request.form['identity']
        password = request.form['password']

        db = get_db()
        cursor = db.cursor()
        
        # Check if identity already exists
        cursor.execute("SELECT id FROM users WHERE identity = ?", (identity,))
        if cursor.fetchone():
            flash('This identity is already taken. Please choose another one.', 'error')
            return render_template('signup.html', identity=identity)
        
        try:
            cursor.execute("INSERT INTO users (identity, password) VALUES (?, ?)", (identity, password))
            db.commit()
            session['user'] = identity
            flash('Account created successfully! Welcome!', 'success')
            return redirect(url_for('home'))
        except Exception as e:
            flash('An error occurred during signup. Please try again.', 'error')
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
            flash(f'Welcome back, {user[0]}!', 'success')
            return redirect(url_for('home'))
        else:
            # Check if user exists with wrong password
            cursor.execute("SELECT identity FROM users WHERE identity=?", (identity,))
            user_exists = cursor.fetchone()
            
            if user_exists:
                flash('Incorrect password. Please try again.', 'error')
            else:
                flash('User not found. Please check your identity or sign up.', 'error')
            
            return render_template('login.html', identity=identity)

    return render_template('login.html')


def logout():
    session.pop('user', None)
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('home'))


def register(app):
    app.add_url_rule('/signup', endpoint='signup', view_func=signup, methods=['GET', 'POST'])
    app.add_url_rule('/login', endpoint='login', view_func=login, methods=['GET', 'POST'])
    app.add_url_rule('/logout', endpoint='logout', view_func=logout)