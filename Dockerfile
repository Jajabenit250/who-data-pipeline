FROM python:3.9-slim

WORKDIR /app

# Install system dependencies (for psycopg2 build if needed)
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Default command (can be overridden)
CMD ["python", "src/pipeline.py", "--all"]
