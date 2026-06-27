# ---- Build Stage ----
FROM python:3.9-slim AS builder

WORKDIR /app

# Install dependencies into a separate layer for caching
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ---- Runtime Stage ----
FROM python:3.9-slim

LABEL maintainer="Lakshmi Karthik Borra"
LABEL description="Data Quality Validation Framework"
LABEL version="1.0.0"

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.9/site-packages /usr/local/lib/python3.9/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy source code
COPY src/ ./src/
COPY examples/ ./examples/

# Create output directory for reports
RUN mkdir -p /app/output

# Set PYTHONPATH so src.data_validator is importable
ENV PYTHONPATH=/app

# Set the entrypoint to our CLI module
ENTRYPOINT ["python", "-m", "src.data_validator"]

# Default: run against the example data (overridable via docker-compose command)
CMD ["run", \
     "--config", "/app/examples/suite.yaml", \
     "--data", "/app/examples/sample_data.csv", \
     "--output", "/app/output/validation_report.json", \
     "--verbose"]
