from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    role = db.Column(db.String(20), nullable=False) # admin, sogl, isp, zaya
    # в продакшене используйте werkzeug.security.generate_password_hash
    password_hash = db.Column(db.String(120)) 

class RequestItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(50), default='Новое') # Новое, В работе, На согласовании, Согласовано, Исполнено, Отменено, Отклонено
    executor_comment = db.Column(db.Text, default='')
    approver_comment = db.Column(db.Text, default='')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    process_instance_id = db.Column(db.String(100), nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'status': self.status,
            'executor_comment': self.executor_comment,
            'approver_comment': self.approver_comment,
            'created_at': self.created_at.isoformat(),
            'process_instance_id': self.process_instance_id
        }