# CreatorOne remote-access gate (our own code, Python standard library only)
FROM python:3.13-slim
RUN useradd -u 1000 -m gate && mkdir -p /logs && chown gate /logs
COPY gate.py /opt/c1/gate.py
USER 1000
EXPOSE 21117 21120
HEALTHCHECK --interval=20s --timeout=5s CMD python3 -c "import socket;socket.create_connection(('127.0.0.1',21117),3)"
CMD ["python3", "/opt/c1/gate.py"]
