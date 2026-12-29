FROM python:3.12-slim
LABEL org.opencontainers.image.licenses="Apache-2.0"
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY LICENSE ./
COPY app ./app
USER 65532:65532
EXPOSE 8765
CMD ["python", "-m", "app.main"]
