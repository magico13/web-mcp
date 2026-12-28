# Use Python 3.14 slim image as base, pinned by digest (multi-arch);
# dependabot keeps this updated
FROM python:3.14-slim@sha256:6d1ef73b35eb9aa9e2e268517bc82e2e8ec7a74dbac397b46c70b020331084d0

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
