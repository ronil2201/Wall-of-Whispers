#!/usr/bin/env python3
"""
Database Migration Script
Migrates from category+mood schema to post_type schema.
- Adds post_type column (copied from category if present)
- Removes mood column references (column stays in DB but is ignored)
- Backfills reaction columns if missing
"""
import sqlite3
import os


def migrate_database(db_path='secrets.db'):
    if not os.path.exists(db_path):
        print(f"❌ Database file '{db_path}' not found!")
        return False

    print(f"🔧 Migrating database: {db_path}")

    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Check existing columns
        cursor.execute("PRAGMA table_info(secrets)")
        existing_cols = [col[1] for col in cursor.fetchall()]
        print(f"📋 Existing columns: {existing_cols}")

        # 1. Add post_type column
        if 'post_type' not in existing_cols:
            cursor.execute("ALTER TABLE secrets ADD COLUMN post_type TEXT")
            print("✅ Added column: post_type")
        else:
            print("⭕  Column 'post_type' already exists")

        # 2. Backfill post_type from category (for existing rows)
        if 'category' in existing_cols:
            cursor.execute("""
                UPDATE secrets SET post_type = category
                WHERE post_type IS NULL AND category IS NOT NULL
            """)
            updated = cursor.rowcount
            print(f"✅ Backfilled post_type from category for {updated} rows")

            # Set a default for any remaining NULL post_types
            cursor.execute("""
                UPDATE secrets SET post_type = 'Confession'
                WHERE post_type IS NULL
            """)
            if cursor.rowcount:
                print(f"✅ Set default post_type='Confession' for {cursor.rowcount} rows")

        # 3. Add reaction columns if missing
        reaction_columns = [
            ("reactions_love",    "INTEGER DEFAULT 0"),
            ("reactions_laugh",   "INTEGER DEFAULT 0"),
            ("reactions_wow",     "INTEGER DEFAULT 0"),
            ("reactions_sad",     "INTEGER DEFAULT 0"),
            ("reactions_angry",   "INTEGER DEFAULT 0"),
            ("reactions_support", "INTEGER DEFAULT 0"),
        ]
        for col_name, col_type in reaction_columns:
            if col_name not in existing_cols:
                cursor.execute(f"ALTER TABLE secrets ADD COLUMN {col_name} {col_type}")
                print(f"✅ Added column: {col_name}")
            else:
                print(f"⭕  Column '{col_name}' already exists")

        # 4. Add hashtags column if missing
        if 'hashtags' not in existing_cols:
            cursor.execute("ALTER TABLE secrets ADD COLUMN hashtags TEXT")
            print("✅ Added column: hashtags")

        # 5. Add unique_slug column if missing
        if 'unique_slug' not in existing_cols:
            cursor.execute("ALTER TABLE secrets ADD COLUMN unique_slug TEXT")
            print("✅ Added column: unique_slug")
            # Backfill slugs
            import uuid
            cursor.execute("SELECT id FROM secrets WHERE unique_slug IS NULL")
            for row in cursor.fetchall():
                cursor.execute("UPDATE secrets SET unique_slug = ? WHERE id = ?",
                               (str(uuid.uuid4())[:8], row[0]))
            print("✅ Backfilled unique_slug for existing rows")

        # 6. Create hashtags table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hashtags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tag TEXT NOT NULL,
                secret_id INTEGER NOT NULL,
                UNIQUE(tag, secret_id),
                FOREIGN KEY(secret_id) REFERENCES secrets(id) ON DELETE CASCADE
            )
        ''')
        print("✅ hashtags table ready")

        conn.commit()
        conn.close()

        print("\n🎉 Migration completed successfully!")
        return True

    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("DATABASE MIGRATION: category+mood → post_type")
    print("=" * 60)
    print()
    db_path = input("Enter database path (press Enter for 'secrets.db'): ").strip()
    if not db_path:
        db_path = 'secrets.db'
    migrate_database(db_path)
    print()
    print("=" * 60)