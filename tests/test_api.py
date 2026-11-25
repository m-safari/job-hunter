"""End-to-end smoke test: API -> crawl -> bus -> worker -> repository -> API."""

import time

from fastapi.testclient import TestClient

from job_hunter.api.app import create_app
from job_hunter.config import Settings
from job_hunter.domain.models import SourceConfig


def test_manual_run_flows_through_pipeline() -> None:
    # enabled=False: the scheduler does not run it; we trigger it manually.
    settings = Settings(
        sources=[
            SourceConfig(
                name="m", type="mock", enabled=False, options={"pages": 1, "jobs_per_page": 2}
            )
        ]
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/sources").json()["available_types"] == ["mock"]

        run = client.post("/sources/m/run").json()
        assert run["status"] == "succeeded" and run["jobs_collected"] == 2
        assert client.post("/sources/nope/run").status_code == 404

        # The worker processes asynchronously; poll briefly.
        for _ in range(50):
            jobs = client.get("/jobs").json()
            if len(jobs) == 2:
                break
            time.sleep(0.05)
        assert len(jobs) == 2
        assert len(client.get("/runs", params={"source": "m"}).json()) == 1
