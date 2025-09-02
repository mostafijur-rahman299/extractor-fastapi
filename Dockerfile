FROM python:3.13-slim

WORKDIR /app

# Install system dependencies for spaCy
RUN apt-get update && \
    apt-get install -y gcc g++ curl && \
    rm -rf /var/lib/apt/lists/*

# Install dependencies first (for caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install spaCy model
RUN python -m spacy download en_core_web_sm

# Copy project files
COPY . .

# Expose port 8005
EXPOSE 8005

# Use reload for development (can change to workers in prod)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005", "--reload"]
