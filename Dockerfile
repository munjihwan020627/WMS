FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/wms
COPY requirements.txt .
COPY deploy/requirements.txt deploy/requirements.txt
RUN pip install --no-cache-dir -r deploy/requirements.txt && useradd -u 10001 -M wms
COPY manage.py .
COPY start_django start_django
COPY accounts accounts
COPY app app
RUN mkdir -p media /var/log/stockflow && chown wms media /var/log/stockflow && SERVE_STATIC=1 python manage.py collectstatic --noinput
USER wms
CMD ["gunicorn", "--workers=2", "--bind=0.0.0.0:8000", "start_django.wsgi:application"]
