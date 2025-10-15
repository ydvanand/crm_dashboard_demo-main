from models import db, User
from app import app
from werkzeug.security import generate_password_hash

with app.app_context():
    # --- Create Admin ---
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username="admin",
            password=generate_password_hash("admin123", method="sha256"),
            is_admin=True
        )
        db.session.add(admin)

    # --- Create Normal User ---
    user = User.query.filter_by(username='user1').first()
    if not user:
        user = User(
            username="user1",
            password=generate_password_hash("user123", method="sha256"),
            is_admin=False
        )
        db.session.add(user)

    db.session.commit()
    print("Users created successfully!")
    print("Admin -> username: admin, password: admin123")
    print("User -> username: user1, password: user123")
