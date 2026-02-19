from flask import g, current_app
import sqlite3


def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(current_app.config.get('DATABASE', 'secrets.db'))
        db.row_factory = sqlite3.Row
    return db


def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_connection)
    app.config.setdefault('DATABASE', 'secrets.db')


def init_db(app=None):
    if app is None:
        app = current_app

    with app.app_context():
        db = get_db()
        cursor = db.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS secrets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                unique_slug TEXT UNIQUE NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                likes INTEGER DEFAULT 0,
                comments INTEGER DEFAULT 0,
                hype INTEGER DEFAULT 0,
                posted_by TEXT,
                post_type TEXT,
                hashtags TEXT,
                reactions_love INTEGER DEFAULT 0,
                reactions_laugh INTEGER DEFAULT 0,
                reactions_wow INTEGER DEFAULT 0,
                reactions_sad INTEGER DEFAULT 0,
                reactions_angry INTEGER DEFAULT 0,
                reactions_support INTEGER DEFAULT 0,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Migration: add post_type column if upgrading from old schema
        try:
            cursor.execute("ALTER TABLE secrets ADD COLUMN post_type TEXT")
        except sqlite3.OperationalError:
            pass  # Column already exists

        # Migration: add hashtags column if missing
        try:
            cursor.execute("ALTER TABLE secrets ADD COLUMN hashtags TEXT")
        except sqlite3.OperationalError:
            pass

        # Migration: add unique_slug column if missing
        try:
            cursor.execute("ALTER TABLE secrets ADD COLUMN unique_slug TEXT")
        except sqlite3.OperationalError:
            pass

        # Backfill unique_slug for rows that lack one
        cursor.execute("SELECT id FROM secrets WHERE unique_slug IS NULL")
        secrets_without_slug = cursor.fetchall()
        if secrets_without_slug:
            import uuid
            for secret in secrets_without_slug:
                unique_slug = str(uuid.uuid4())[:8]
                cursor.execute("UPDATE secrets SET unique_slug = ? WHERE id = ?",
                               (unique_slug, secret[0]))
            db.commit()

        # Migration: backfill post_type from old category column if it exists
        try:
            cursor.execute("PRAGMA table_info(secrets)")
            cols = [c[1] for c in cursor.fetchall()]
            if 'category' in cols and 'post_type' in cols:
                cursor.execute("""
                    UPDATE secrets SET post_type = category
                    WHERE post_type IS NULL AND category IS NOT NULL
                """)
                db.commit()
        except Exception:
            pass

        # Migration: add reaction columns if missing
        reaction_columns = ['reactions_love', 'reactions_laugh', 'reactions_wow',
                            'reactions_sad', 'reactions_angry', 'reactions_support']
        for col in reaction_columns:
            try:
                cursor.execute(f"ALTER TABLE secrets ADD COLUMN {col} INTEGER DEFAULT 0")
            except sqlite3.OperationalError:
                pass

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                secret_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                posted_by TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(secret_id) REFERENCES secrets(id)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT NOT NULL,
                target_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                reason TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'pending'
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                identity TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                avatar_seed TEXT,
                avatar_style TEXT DEFAULT 'adventurer',
                avatar_bg TEXT DEFAULT '4ecdc4'
            )
        ''')

        # Migration: add avatar columns to existing users table
        for col_def in [
            "avatar_seed TEXT",
            "avatar_style TEXT DEFAULT 'adventurer'",
            "avatar_bg TEXT DEFAULT '4ecdc4'",
        ]:
            try:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {col_def}")
            except Exception:
                pass

        # Backfill avatar_seed for users that don't have one yet
        cursor.execute("SELECT identity FROM users WHERE avatar_seed IS NULL")
        users_no_seed = cursor.fetchall()
        if users_no_seed:
            import uuid as _uuid
            for u in users_no_seed:
                seed = str(_uuid.uuid4())[:12]
                cursor.execute("UPDATE users SET avatar_seed = ? WHERE identity = ?", (seed, u[0]))
            db.commit()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_identity TEXT NOT NULL,
                secret_id INTEGER NOT NULL,
                interaction_type TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_identity, secret_id, interaction_type),
                FOREIGN KEY(secret_id) REFERENCES secrets(id) ON DELETE CASCADE
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_identity TEXT NOT NULL,
                secret_id INTEGER NOT NULL,
                reaction_type TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_identity, secret_id, reaction_type),
                FOREIGN KEY(secret_id) REFERENCES secrets(id) ON DELETE CASCADE
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_identity TEXT NOT NULL,
                secret_id INTEGER NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_identity, secret_id),
                FOREIGN KEY(secret_id) REFERENCES secrets(id) ON DELETE CASCADE
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hashtags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tag TEXT NOT NULL,
                secret_id INTEGER NOT NULL,
                UNIQUE(tag, secret_id),
                FOREIGN KEY(secret_id) REFERENCES secrets(id) ON DELETE CASCADE
            )
        ''')

        db.commit()