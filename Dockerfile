# 1. Используем лёгкий базовый образ Python
FROM python:3.11-slim

# 2. Задаём рабочую директорию внутри контейнера
WORKDIR /app

# 3. Копируем зависимости
COPY requirements.txt .

# 4. Устанавливаем зависимости
RUN pip install --no-cache-dir -r requirements.txt

# 5. Копируем весь код бота
COPY . .

# 6. Запускаем бота
CMD ["python", "bot.py"]
