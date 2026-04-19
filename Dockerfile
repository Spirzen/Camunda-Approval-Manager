FROM python:3.9-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем весь проект в /app
COPY . .

# Запускаем скрипт. Он должен лежать в корне проекта (app/main.py)
CMD ["python", "main.py"]