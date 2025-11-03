#!/usr/bin/env bash
# exit on error
set -o errexit

#Install dependencies
pip install -r requirements.txt

#Install Tesseract OCT
apt-get update
apt-get install -y tesseract-ocr