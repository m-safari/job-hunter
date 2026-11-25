import uvicorn

from job_hunter.config import Settings


def main() -> None:
    settings = Settings()
    uvicorn.run(
        "job_hunter.api.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
    )


if __name__ == "__main__":
    main()
