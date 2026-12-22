FROM python:3.12-slim
WORKDIR /srv
COPY app.py traffic.py ./
ENV HOST=0.0.0.0 PYTHONUNBUFFERED=1 PYTHONUTF8=1
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD ["python","-c","from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=2)"]
CMD ["python", "app.py"]
