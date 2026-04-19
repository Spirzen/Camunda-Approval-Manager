import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('APP_SECRET_KEY', 'dev_key')
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.environ.get('DB_PATH', './data/app.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    CAMUNDA_BASE_URL = os.environ.get('CAMUNDA_BASE_URL', 'http://localhost:8080/engine-rest')
    CAMUNDA_USER = os.environ.get('CAMUNDA_USER', 'admin')
    CAMUNDA_PASSWORD = os.environ.get('CAMUNDA_PASSWORD', 'admin')
    
    BPMN_FILE_PATH = os.path.join(os.path.dirname(__file__), '..', 'bpmn', 'approval-process.bpmn')