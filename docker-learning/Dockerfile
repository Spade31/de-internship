FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir \
    pandas \
    pyarrow \
    python-dotenv \
    sqlalchemy \
    psycopg2-binary

COPY src ./src

CMD ["python", "src/ingest/load_trips.py"]