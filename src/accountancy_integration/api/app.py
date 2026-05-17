from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from accountancy_integration.api.routes import journey, oauth, sync, xero
from accountancy_integration.db.session import init_db
from accountancy_integration.services.scheduler import start_scheduler, stop_scheduler

WEB_DIR = Path(__file__).resolve().parents[3] / "web" / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="Accountancy Integration",
    description="Connect merchants to FreeAgent, Xero, QuickBooks, Sage, and Zoho Books",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(journey.router)
app.include_router(oauth.router)
app.include_router(xero.router)
app.include_router(sync.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "accountancy-integration"}


@app.get("/")
@app.get("/connect")
async def customer_journey() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


if WEB_DIR.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")
