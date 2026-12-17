FROM python:3.12-slim
WORKDIR /app
RUN python -m pip install --no-cache-dir --disable-pip-version-check fastapi==0.141.1 uvicorn==0.52.1 httpx==0.28.1 cryptography==50.0.2
COPY service.py ./
USER 10001:10001
HEALTHCHECK --interval=60s --timeout=20s --start-period=25s --retries=2 CMD ["python", "-c", "import http.client as h; c=h.HTTPConnection('127.0.0.1',8080,timeout=18); c.request('GET','/ready'); exit(c.getresponse().status!=200)"]
CMD ["python","-B","-m","uvicorn","service:app","--host","0.0.0.0","--port","8080","--no-proxy-headers","--no-access-log"]
