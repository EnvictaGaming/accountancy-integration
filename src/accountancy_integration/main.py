import uvicorn

from accountancy_integration.config import settings


def run() -> None:
    uvicorn.run(
        "accountancy_integration.api.app:app",
        host="0.0.0.0",
        port=settings.port,
        reload=settings.node_env == "development",
    )


if __name__ == "__main__":
    run()
