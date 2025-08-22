FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY proxy /app/proxy
COPY repro /app/repro
COPY export_audit_pack.py /app/export_audit_pack.py
COPY README.md /app/README.md

EXPOSE 8080
CMD ["uvicorn", "proxy.app:app", "--host", "0.0.0.0", "--port", "8080"]
