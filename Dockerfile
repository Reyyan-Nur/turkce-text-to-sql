FROM python:3.13-slim
WORKDIR /app

# önce kütüphaneler: kod değişince yeniden kurulmasın
COPY service/requirements.txt service/requirements.txt
RUN pip install --no-cache-dir -r service/requirements.txt

COPY ortak.py .
COPY eval eval
COPY router router
COPY service service

# 0.0.0.0: konteynerin dışından erişilebilsin
CMD ["uvicorn", "service.main:app", "--host", "0.0.0.0", "--port", "8000"]