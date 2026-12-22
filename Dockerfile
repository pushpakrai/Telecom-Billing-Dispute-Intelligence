FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PORT=10000
COPY requirements.txt .
RUN pip install -r requirements.txt && useradd --create-home --uid 10001 analyst
COPY billing billing
COPY sql sql
COPY dashboard.py .
COPY .streamlit .streamlit
USER analyst
EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','10000')+'/_stcore/health',timeout=3)"
CMD ["sh","-c","exec streamlit run dashboard.py --server.address=0.0.0.0 --server.port=${PORT:-10000}"]
