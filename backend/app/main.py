"""FastAPI entry point. Routers are mounted here."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import health, me

settings = get_settings()
app = FastAPI(title=settings.app_name)

# CORS: browsers block a page on one origin (the frontend, localhost:5173) from reading
# responses from another (this API, localhost:8000) unless the API says that origin is OK.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,  # exact list, never "*"
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    # We authenticate with an Authorization header, not cookies, so browsers never
    # need to attach cookies cross-site. Keeping this off rules out CSRF-style attacks.
    allow_credentials=False,
    max_age=600,  # browsers may cache the preflight answer for 10 minutes
)

app.include_router(health.router)
app.include_router(me.router)
