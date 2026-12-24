# CreatorOne Control: dashboard, job runner and backups. Python standard library only.
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends git postgresql-client ca-certificates \
    && rm -rf /var/lib/apt/lists/* && useradd -u 1000 -m c1 \
    && mkdir -p /state /remote-policy && chown c1 /state /remote-policy   # volumes start with this owner
COPY c1control /opt/c1/c1control
WORKDIR /opt/c1
USER 1000
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8080/api/healthz',timeout=4)"
CMD ["python", "-m", "c1control"]
