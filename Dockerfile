# Use an official Python runtime as a parent image
FROM python:3.13-slim

# Set the working directory in the container
WORKDIR /app

# Install Tesseract OCR
RUN apt-get update && apt-get install -y tesseract-ocr && rm -rf /var/lib/apt/lists/*

# Copy the backend code into the container
COPY backend/ .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt
