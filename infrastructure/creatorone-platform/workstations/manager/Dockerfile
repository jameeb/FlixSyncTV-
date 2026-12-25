# CreatorOne Windows workstations manager (our own code, Python standard library only).
# It holds the Docker socket, so it runs on a private network and answers only the dashboard.
FROM python:3.13-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends iptables && rm -rf /var/lib/apt/lists/*
COPY manager.py /opt/c1/manager.py
EXPOSE 8095
HEALTHCHECK --interval=30s --timeout=5s CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8095/healthz',timeout=4)"
CMD ["python3", "/opt/c1/manager.py"]
