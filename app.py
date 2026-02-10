from flask import Flask
import os
from model import init_db, init_app
from secrets_routes import register as register_secrets
from auth import register as register_auth
from admin import register as register_admin
from timezone_utils import format_timestamp, format_timestamp_relative


app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supersecretkey123")
app.config.setdefault('DATABASE', 'secrets.db')
init_app(app)

# Register custom Jinja filters for timezone conversion
app.jinja_env.filters['format_time'] = format_timestamp
app.jinja_env.filters['relative_time'] = format_timestamp_relative

# Register route groups
register_secrets(app)
register_auth(app)
register_admin(app)


if __name__ == "__main__":
    init_db(app)
    app.run(debug=True)