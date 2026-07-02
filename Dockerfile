# Python slim base
FROM python:3.12-slim

# Create non-root user
RUN useradd -m -u 10001 appuser

# Workdir
WORKDIR /app

# Copy dependency files first for better caching
COPY requirements.txt /app/requirements.txt

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app.py /app/

# Ensure runtime dirs exist and have correct owner
RUN chown -R appuser:appuser /app

# Drop privileges
USER appuser

# Version build argument and env var
ARG VERSION=unknown
ENV APP_VERSION=$VERSION
ENV PYTHONUNBUFFERED=1

# Expose Streamlit default port
EXPOSE 8501

# Run Streamlit
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
