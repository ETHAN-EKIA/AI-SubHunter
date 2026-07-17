"""
AI SubHunter CMS — FastAPI entry point.
License key management server + admin panel.
Run on 127.0.0.1:8765
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db, seed_default_licenses
from .routes import licenses, admin, cloud, orders

app = FastAPI(title="AI SubHunter CMS", version="1.0.0")

# CORS — allow all origins for dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(licenses.router)
app.include_router(admin.router)
app.include_router(cloud.router)
app.include_router(orders.router)


@app.on_event("startup")
def on_startup():
    """Initialize DB tables and pre-seed license keys on first run."""
    from .config import SECRET_KEY
    if SECRET_KEY == "change-me-in-production":
        import logging
        logging.warning("CMS SECRET_KEY is default! Set CMS_SECRET_KEY env var in production.")
    init_db()
    seed_default_licenses()


@app.get("/")
def root():
    return {"success": True, "data": {"name": "AI SubHunter CMS", "version": "1.0.0"}}
