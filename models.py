from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(db.Model, UserMixin):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

    def __repr__(self):
        return f"<User {self.username}, Admin: {self.is_admin}>"

class Lead(db.Model):
    __tablename__ = 'leads'
    id = db.Column(db.Integer, primary_key=True)
    customer = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=True)
    source = db.Column(db.String(100), nullable=True)
    stage = db.Column(db.String(50), nullable=True)
    since = db.Column(db.DateTime, default=datetime.utcnow)  # You can keep this if you want
    created_at = db.Column(db.DateTime, default=datetime.utcnow)  # NEW: track lead creation
    last_talk = db.Column(db.DateTime, nullable=True)
    next_requirements = db.Column(db.String(200), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return f"<Lead {self.customer}, Stage: {self.stage}>"
