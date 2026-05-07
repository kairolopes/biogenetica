FROM python:3.13-slim

WORKDIR /app
COPY . /app
ENV BASE_PATH=/
ENV PYTHONUNBUFFERED=1
EXPOSE 10000
CMD ["python3", "app/server.py"]
