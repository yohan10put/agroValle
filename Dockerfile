FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 DJANGO_SERVIR_MEDIA=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN DATABASE_URL=postgres://build:build@localhost/build DJANGO_DEBUG=0 DJANGO_SECRET_KEY=build python manage.py collectstatic --noinput

# Descarga el modelo CLIP ViT-B/32 cuantizado (~85 MB) para análisis local (0 tokens) en la nube
RUN mkdir -p /app/modelos_ia && python -c "import urllib.request; urllib.request.urlretrieve('https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/main/onnx/vision_model_quantized.onnx', '/app/modelos_ia/clip_vision.onnx')"

RUN useradd --create-home app && mkdir -p /app/media && chown -R app /app/media /app/modelos_ia
USER app

EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && (python -c \"import os,django; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; django.setup(); from apps.cuentas.models import Usuario; raise SystemExit(0 if Usuario.objects.exists() else 1)\" || python manage.py cargar_datos_iniciales --demo) && python manage.py cargar_enfermedades && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2 --threads 2 --timeout 120"]
