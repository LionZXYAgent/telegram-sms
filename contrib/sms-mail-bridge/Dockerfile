FROM python:3.13-slim
WORKDIR /app
COPY relay.py /app/relay.py
USER 65532:65532
ENV LISTEN_HOST=0.0.0.0
EXPOSE 8080
CMD ["python", "-I", "/app/relay.py"]
