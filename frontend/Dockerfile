FROM python:3.11.18-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
WORKDIR /srv/reviewiq
RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir pip==26.3 setuptools==84.1.0 \
    && pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 reviewiq
COPY . frontend/
ENV PYTHONPATH=/srv/reviewiq STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
USER reviewiq
CMD ["python", "-m", "streamlit", "run", "frontend/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
