"""Uvicorn deployment entrypoint. Fail startup if required settings are missing."""
from application import make_app

app = make_app()
