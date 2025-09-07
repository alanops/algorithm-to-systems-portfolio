FROM python:3.10-slim

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy setup files
COPY setup.py ./
COPY src/ ./src/

# Install package
RUN pip install --no-cache-dir -e .

# Create volume for logs
VOLUME ["/logs"]

# Default to analyzing nginx logs
ENTRYPOINT ["log-analyzer"]
CMD ["--help"]