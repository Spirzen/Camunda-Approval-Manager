from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from app.config import Config
from app.models import db, User, RequestItem
import requests
import json
import os

def get_auth_headers():
    """Возвращает словарь заголовков с авторизацией"""
    auth = requests.auth.HTTPBasicAuth(Config.CAMUNDA_USER, Config.CAMUNDA_PASSWORD)
    return {'Authorization': f'Basic {auth.headers["Authorization"].split(" ")[1]}'}

def create_app():
    app = Flask(__name__, template_folder='app/templates')
    app.config.from_object(Config)
    db.init_app(app)
    
    @app.route('/')
    def index():
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        user = db.session.get(User, session['user_id'])

        if user.role == 'zaya':
            requests_list = RequestItem.query.filter_by().all() 
            pass 
        elif user.role in ['isp', 'sogl']:
        # В реальном проекте здесь нужна логика проверки прав доступа к конкретным задачам
            pass
    
    # В идеале нужно фильтровать по статусу, чтобы не видеть закрытые
        requests_list = RequestItem.query.order_by(RequestItem.created_at.desc()).all()

        return render_template('index.html', user=user, requests=requests_list)

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')
            
            user = User.query.filter_by(username=username).first()
            if user and user.password_hash == password:
                session['user_id'] = user.id
                session['role'] = user.role
                return redirect(url_for('index'))
            flash('Неверный логин или пароль')
        return render_template('login.html')

    @app.route('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'))

    @app.route('/requests/create', methods=['GET', 'POST'])
    def create_request():
        if session.get('role') != 'Заявитель':
            flash('Доступ запрещен')
            return redirect(url_for('index'))
            
        if request.method == 'POST':
            title = request.form.get('title')
            desc = request.form.get('description')
            
            new_req = RequestItem(title=title, description=desc)
            db.session.add(new_req)
            db.session.commit()
            
            start_process(new_req.id)
            
            flash('Обращение создано и отправлено в обработку.')
            return redirect(url_for('index'))
            
        return render_template('create_request.html')

    @app.route('/requests/<int:req_id>', methods=['GET', 'POST'])
    def handle_request(req_id):
        req = db.session.get(RequestItem, req_id)
        if not req:
            flash('Заявка не найдена')
            return redirect(url_for('index'))
        
        role = session.get('role')
        
        if request.method == 'POST':
            action = request.form.get('action')
            
            if role == 'Исполнитель':
                if action == 'take_work':
                    req.status = 'В работе'
                    complete_task_in_camunda(req, 'ExecutorTask')
                elif action == 'reject':
                    req.status = 'Отклонено'
                    terminate_process_in_camunda(req)
                elif action == 'submit_to_approve':
                    req.status = 'На согласовании'
                    complete_task_in_camunda(req, 'ExecutorTask')
                elif action == 'finalize':
                    req.status = 'Исполнено'
                    complete_task_in_camunda(req, 'FinalizeTask')
                    
            elif role == 'Согласующий':
                if action == 'approve':
                    req.status = 'Согласовано'
                    complete_task_in_camunda(req, 'ApproverTask')
                elif action == 'disapprove':
                    req.status = 'В работе'
                    complete_task_in_camunda(req, 'ApproverTask')
            
            db.session.commit()
            flash('Действие выполнено.')
            return redirect(url_for('index'))

        return render_template('request_detail.html', req=req, role=role)

    # Инициализация БД и пользователей
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            users_data = [
                ('admin', 'Администратор', 'admin'),
                ('sogl', 'Согласующий', 'sogl'),
                ('isp', 'Исполнитель', 'isp'),
                ('zaya', 'Заявитель', 'zaya')
            ]
            for u in users_data:
                user = User(username=u[0], role=u[1], password_hash=u[2])
                db.session.add(user)
            db.session.commit()
            
        deploy_bpmn(app)

    return app

def deploy_bpmn(app):
    bpmn_path = Config.BPMN_FILE_PATH
    if not os.path.exists(bpmn_path):
        print(f"BPMN файл не найден: {bpmn_path}")
        return
        
    auth = requests.auth.HTTPBasicAuth(Config.CAMUNDA_USER, Config.CAMUNDA_PASSWORD)
    
    try:
        with open(bpmn_path, 'rb') as f:
            files = {'deployment': ('approval-process.bpmn', f)}
            
            url = f"{Config.CAMUNDA_BASE_URL}/deployment/create"
            
            resp = requests.post(url, auth=auth, files=files)
            
        if resp.status_code in [200, 201]:
            print("BPMN процесс успешно загружен в Camunda.")
            deployment_id = resp.json().get('id')
            print(f"ID Деплоя: {deployment_id}")
        else:
            print(f"Ошибка загрузки BPMN: {resp.status_code} - {resp.text}")
    except Exception as e:
        print(f"Ошибка соединения с Camunda: {e}")

def start_process(request_id):
    payload = {"variables": {"requestId": {"value": str(request_id)}}}
    auth = requests.auth.HTTPBasicAuth(Config.CAMUNDA_USER, Config.CAMUNDA_PASSWORD)
    
    resp = requests.post(
        f"{Config.CAMUNDA_BASE_URL}/process-definition/key/ApprovalProcess/start",
        headers={'Content-Type': 'application/json'},
        auth=auth,
        json=payload
    )
    
    if resp.status_code == 201:
        data = resp.json()
        instance_id = data['id']
        req_item = RequestItem.query.get(request_id)
        req_item.process_instance_id = instance_id
        db.session.commit()
    else:
        print(f"Ошибка старта процесса: {resp.text}")

def complete_task_in_camunda(req_item, task_key):
    auth = requests.auth.HTTPBasicAuth(Config.CAMUNDA_USER, Config.CAMUNDA_PASSWORD)
    
    resp = requests.get(
        f"{Config.CAMUNDA_BASE_URL}/task?processInstanceId={req_item.process_instance_id}",
        auth=auth
    )
    
    tasks = resp.json()
    if tasks:
        task = tasks[0] 
        requests.post(
            f"{Config.CAMUNDA_BASE_URL}/task/{task['id']}/complete",
            headers={'Content-Type': 'application/json'},
            auth=auth,
            json={}
        )

def terminate_process_in_camunda(req_item):
    auth = requests.auth.HTTPBasicAuth(Config.CAMUNDA_USER, Config.CAMUNDA_PASSWORD)
    
    requests.post(
        f"{Config.CAMUNDA_BASE_URL}/process-instance/{req_item.process_instance_id}/terminate",
        headers={'Content-Type': 'application/json'},
        auth=auth,
        json={}
    )

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)