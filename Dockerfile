# Use Python 3.15 slim image as base, pinned by digest (multi-arch);
# dependabot keeps this updated
FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY app.py .
COPY duckduckgo_search.py .
COPY goggles.py .
COPY web_wrapper.py .
COPY nws_forecast.py .

# Expose port 8000
EXPOSE 8000

# Run the application
CMD ["python", "app.py"]
