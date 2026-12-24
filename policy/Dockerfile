FROM python:3.13.18-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements.txt ./
# pip goes away once it has done its job: the service does not need it, and neither does an attacker.
RUN pip install --require-hashes --no-deps -r requirements.txt && pip uninstall --yes pip
COPY src/policy_service ./policy_service

USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
CMD ["uvicorn", "--factory", "policy_service.api:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-server-header"]
