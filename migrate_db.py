"""
Migration Script for Secret Platform
Adds one-time like/hype functionality to existing database
"""

import sqlite3
import sys

def migrate_database(db_path='secrets.db'):
    """
    Migrate existing database to support one-time likes/hypes
    """
    try:
        print(f"🔄 Connecting to database: {db_path}")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("\n📋 Starting migration...")
        
        # Step 1: Create user_interactions table
        print("\n1️⃣ Creating user_interactions table...")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_identity TEXT NOT NULL,
                secret_id INTEGER NOT NULL,
                interaction_type TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_identity, secret_id, interaction_type),
                FOREIGN KEY(secret_id) REFERENCES secrets(id) ON DELETE CASCADE
            );
        ''')
        print("   ✅ user_interactions table created")
        
        # Step 2: Add posted_by column to comments (if it doesn't exist)
        print("\n2️⃣ Updating comments table...")
        try:
            cursor.execute("SELECT posted_by FROM comments LIMIT 1")
            print("   ℹ️  posted_by column already exists")
        except sqlite3.OperationalError:
            cursor.execute("ALTER TABLE comments ADD COLUMN posted_by TEXT")
            print("   ✅ posted_by column added to comments")
        
        # Step 3: Create indexes for better performance
        print("\n3️⃣ Creating indexes...")
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_user_interactions_lookup 
            ON user_interactions(user_identity, secret_id, interaction_type)
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_user_interactions_secret 
            ON user_interactions(secret_id)
        ''')
        print("   ✅ Indexes created")
        
        # Commit changes
        conn.commit()
        
        # Step 4: Verify migration
        print("\n4️⃣ Verifying migration...")
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='user_interactions'")
        if cursor.fetchone():
            print("   ✅ user_interactions table verified")
        else:
            print("   ❌ Migration failed - table not found")
            return False
        
        # Show statistics
        print("\n📊 Database Statistics:")
        cursor.execute("SELECT COUNT(*) FROM secrets")
        print(f"   Secrets: {cursor.fetchone()[0]}")
        
        cursor.execute("SELECT COUNT(*) FROM users")
        print(f"   Users: {cursor.fetchone()[0]}")
        
        cursor.execute("SELECT COUNT(*) FROM comments")
        print(f"   Comments: {cursor.fetchone()[0]}")
        
        cursor.execute("SELECT COUNT(*) FROM user_interactions")
        print(f"   User Interactions: {cursor.fetchone()[0]}")
        
        print("\n✅ Migration completed successfully!")
        print("\n📝 Next steps:")
        print("   1. Replace old Python files with updated versions")
        print("   2. Replace detail.html with detail_updated.html")
        print("   3. Restart your Flask application")
        print("   4. Test like/hype functionality")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"\n❌ Migration failed with error: {e}")
        return False

def rollback_migration(db_path='secrets.db'):
    """
    Rollback migration (use with caution)
    """
    try:
        print(f"⚠️  Rolling back migration for: {db_path}")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Drop user_interactions table
        cursor.execute("DROP TABLE IF EXISTS user_interactions")
        print("✅ user_interactions table dropped")
        
        # Note: We can't remove the posted_by column in SQLite easily
        print("⚠️  Note: posted_by column in comments table cannot be removed in SQLite")
        print("   It will remain but won't cause issues")
        
        conn.commit()
        conn.close()
        
        print("✅ Rollback completed")
        return True
        
    except Exception as e:
        print(f"❌ Rollback failed: {e}")
        return False

if __name__ == "__main__":
    import os
    
    # Check if database exists
    db_file = 'secrets.db'
    if not os.path.exists(db_file):
        print(f"❌ Database file '{db_file}' not found!")
        print("ℹ️  Make sure you're running this script from the same directory as your database.")
        sys.exit(1)
    
    print("=" * 60)
    print("SECRET PLATFORM - DATABASE MIGRATION")
    print("=" * 60)
    print("\nThis script will add one-time like/hype functionality.")
    print("\n⚠️  IMPORTANT: Backup your database before proceeding!")
    
    choice = input("\nProceed with migration? (yes/no): ").strip().lower()
    
    if choice == 'yes':
        success = migrate_database(db_file)
        sys.exit(0 if success else 1)
    else:
        print("\n❌ Migration cancelled")
        sys.exit(0)