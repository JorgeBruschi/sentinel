FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Create non-root user and working directory
RUN useradd --create-home --shell /bin/bash appuser
WORKDIR /app

# Install the package from source
COPY pyproject.toml ./
COPY src/ ./src/

RUN pip install --no-cache-dir .

# Bake the default contract into the image; can be overridden by mounting a
# host directory at /app/contract at runtime.
COPY contract/ ./contract/

# Drop privileges
USER appuser

ENTRYPOINT ["otelgen"]
CMD ["--help"]
