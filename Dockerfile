FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ACW_PROVIDER=simulator \
    ACW_DATA_DIR=/data
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt \
    && groupadd --system --gid 10001 acw \
    && useradd --system --uid 10001 --gid acw --no-create-home --home-dir /data acw \
    && install -d -m 0700 -o acw -g acw /data \
    && touch /data/.acw-volume
COPY *.py ./
COPY static ./static
RUN chmod -R a+rX /app
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import sys, http.client as h; c=h.HTTPConnection('127.0.0.1',8000,timeout=3); c.request('GET','/healthz'); sys.exit(0 if c.getresponse().status==200 else 1)"]
CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log", "--no-proxy-headers"]
