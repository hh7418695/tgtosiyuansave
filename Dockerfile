FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ai_api.py bot.py siyuan_api.py get_notebook_id.py ./

RUN mkdir -p temp_images logs

CMD ["python", "bot.py"]
