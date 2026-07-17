"""CMS configuration — from env vars with sensible defaults."""
import os

SECRET_KEY = os.getenv("CMS_SECRET_KEY", "change-me-in-production")
HOST = os.getenv("CMS_HOST", "127.0.0.1")
PORT = int(os.getenv("CMS_PORT", "8765"))
