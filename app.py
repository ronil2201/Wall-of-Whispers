from flask import Flask
import os
from model import init_db, init_app
from secrets_routes import register as register_secrets
from auth import register as register_auth
from admin import register as register_admin
from notifications_routes import register as register_notifications
from follow_routes import register as register_follows
from timezone_utils import format_timestamp, format_timestamp_relative
from auth import get_avatar_url


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supersecretkey123")
app.config.setdefault('DATABASE', 'secrets.db')
init_app(app)

# Register custom Jinja filters for timezone conversion
app.jinja_env.filters['format_time'] = format_timestamp
app.jinja_env.filters['relative_time'] = format_timestamp_relative

# Make avatar_url() available in all templates
app.jinja_env.globals['avatar_url'] = get_avatar_url

# Register route groups
register_secrets(app)
register_auth(app)
register_admin(app)
register_notifications(app)
register_follows(app)


if __name__ == "__main__":
    init_db(app)
    app.run(debug=True)