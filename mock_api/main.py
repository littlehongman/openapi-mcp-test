"""Mock "build-metrics" service standing in for a real internal API.

Swap this out by pointing the MCP server's API_BASE_URL at the real thing.
Explicit operation_id on each route matters: it becomes the MCP tool name.
"""

from datetime import datetime, timedelta

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

app = FastAPI(title="build-metrics", version="0.1.0")


class Build(BaseModel):
    id: str
    branch: str
    status: str  # success | failed | running
    duration_seconds: int
    started_at: datetime


class MetricsSummary(BaseModel):
    total_builds: int
    success_rate: float
    avg_duration_seconds: float
    failing_branches: list[str]


_NOW = datetime(2026, 7, 6, 12, 0, 0)
_BUILDS: dict[str, Build] = {
    b.id: b
    for b in [
        Build(id="b-101", branch="main", status="success", duration_seconds=412, started_at=_NOW - timedelta(hours=1)),
        Build(id="b-102", branch="feature/mcp-poc", status="failed", duration_seconds=97, started_at=_NOW - timedelta(hours=2)),
        Build(id="b-103", branch="main", status="success", duration_seconds=388, started_at=_NOW - timedelta(hours=5)),
        Build(id="b-104", branch="feature/auth-refactor", status="running", duration_seconds=0, started_at=_NOW - timedelta(minutes=4)),
        Build(id="b-105", branch="feature/mcp-poc", status="failed", duration_seconds=101, started_at=_NOW - timedelta(hours=8)),
    ]
}


@app.get("/builds", operation_id="list_builds", response_model=list[Build])
def list_builds(
    status: str | None = Query(None, description="Filter by status: success, failed, or running"),
    limit: int = Query(20, ge=1, le=100, description="Maximum number of builds to return"),
) -> list[Build]:
    """List recent CI builds, newest first, optionally filtered by status."""
    builds = sorted(_BUILDS.values(), key=lambda b: b.started_at, reverse=True)
    if status is not None:
        builds = [b for b in builds if b.status == status]
    return builds[:limit]


@app.get("/builds/{build_id}", operation_id="get_build", response_model=Build)
def get_build(build_id: str) -> Build:
    """Get full details of a single build by its id (e.g. 'b-101')."""
    build = _BUILDS.get(build_id)
    if build is None:
        raise HTTPException(status_code=404, detail=f"Build {build_id} not found")
    return build


@app.get("/metrics/summary", operation_id="get_metrics_summary", response_model=MetricsSummary)
def get_metrics_summary() -> MetricsSummary:
    """Aggregate build metrics: totals, success rate, and currently failing branches."""
    finished = [b for b in _BUILDS.values() if b.status != "running"]
    successes = [b for b in finished if b.status == "success"]
    return MetricsSummary(
        total_builds=len(_BUILDS),
        success_rate=len(successes) / len(finished) if finished else 0.0,
        avg_duration_seconds=sum(b.duration_seconds for b in finished) / len(finished) if finished else 0.0,
        failing_branches=sorted({b.branch for b in finished if b.status == "failed"}),
    )


@app.post("/builds/{build_id}/retry", operation_id="retry_build", response_model=Build)
def retry_build(build_id: str) -> Build:
    """Re-run a failed build. Returns the new running build."""
    build = _BUILDS.get(build_id)
    if build is None:
        raise HTTPException(status_code=404, detail=f"Build {build_id} not found")
    build.status = "running"
    build.duration_seconds = 0
    return build


@app.get("/admin/config", operation_id="get_admin_config", tags=["internal"])
def get_admin_config() -> dict:
    """Internal-only endpoint; must NOT be exposed as an MCP tool."""
    return {"retention_days": 30, "worker_pool": 8}
