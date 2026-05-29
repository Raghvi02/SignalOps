"""/api/v1 migration copilot endpoints."""

from typing import Any, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from app.auth import require_api_key
from app.logging_setup import get_logger
from app.migration import convert_observability_config
from app.migration_samples import DATADOG_MONITOR, GRAFANA_DASHBOARD, SPLUNK_SAVED_SEARCH

router = APIRouter()
log = get_logger("signalops.migrations")


class MigrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: Literal["datadog", "grafana", "splunk"]
    payload: dict[str, Any] = Field(
        description="Source monitor, dashboard, or saved-search JSON.",
        max_length=100,
    )


@router.get(
    "/migrations/samples",
    summary="Return built-in migration samples",
)
def list_migration_samples() -> dict[str, dict[str, Any]]:
    return {
        "datadog": DATADOG_MONITOR,
        "grafana": GRAFANA_DASHBOARD,
        "splunk": SPLUNK_SAVED_SEARCH,
    }


@router.get(
    "/migrations/demo",
    summary="Convert all built-in samples for the demo dashboard",
)
def demo_migrations() -> dict[str, Any]:
    results = [
        convert_observability_config("datadog", DATADOG_MONITOR),
        convert_observability_config("grafana", GRAFANA_DASHBOARD),
        convert_observability_config("splunk", SPLUNK_SAVED_SEARCH),
    ]
    return {
        "summary": {
            "total_artifacts": len(results),
            "review_required": sum(1 for item in results if item["review_required"]),
            "average_confidence": round(
                sum(float(item["confidence"]) for item in results) / len(results), 2
            ),
        },
        "results": results,
    }


@router.post(
    "/migrations/convert",
    dependencies=[Depends(require_api_key)],
    summary="Convert one observability artifact",
)
def convert_migration(request: MigrationRequest) -> dict[str, Any]:
    result = convert_observability_config(request.platform, request.payload)
    log.info(
        "migration_converted",
        platform=request.platform,
        artifact_type=result["artifact_type"],
        confidence=result["confidence"],
        review_required=result["review_required"],
    )
    return result


@router.get(
    "/migration-copilot",
    response_class=HTMLResponse,
    summary="Open the Migration Copilot demo dashboard",
)
def migration_copilot_dashboard() -> str:
    return """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>SignalOps Migration Copilot</title>
  <style>
    :root {
      color-scheme: dark;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #08111f;
      color: #e5eefc;
    }
    body {
      margin: 0;
      padding: 32px;
      background:
        radial-gradient(circle at top left, rgba(59, 130, 246, 0.24), transparent 32rem),
        #08111f;
    }
    .shell { max-width: 1180px; margin: 0 auto; }
    .hero {
      border: 1px solid rgba(148, 163, 184, 0.24);
      border-radius: 24px;
      padding: 28px;
      background: rgba(15, 23, 42, 0.84);
      box-shadow: 0 24px 80px rgba(0, 0, 0, 0.32);
    }
    h1 { margin: 0 0 10px; font-size: 40px; letter-spacing: -0.04em; }
    h2 { margin: 0 0 12px; font-size: 18px; }
    p { color: #a9b8d0; line-height: 1.6; }
    .cards {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 16px;
      margin: 22px 0;
    }
    .card, .artifact {
      border: 1px solid rgba(148, 163, 184, 0.22);
      border-radius: 18px;
      background: rgba(15, 23, 42, 0.72);
      padding: 18px;
    }
    .metric { font-size: 34px; font-weight: 800; }
    .label { color: #94a3b8; font-size: 13px; text-transform: uppercase; letter-spacing: 0.08em; }
    .artifact { margin-top: 16px; }
    .row { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
    .badge {
      display: inline-flex;
      border-radius: 999px;
      padding: 6px 10px;
      font-size: 12px;
      font-weight: 700;
      background: rgba(59, 130, 246, 0.18);
      color: #bfdbfe;
    }
    .warn { background: rgba(245, 158, 11, 0.16); color: #fde68a; }
    pre {
      overflow-x: auto;
      padding: 14px;
      border-radius: 14px;
      background: #020617;
      border: 1px solid rgba(148, 163, 184, 0.16);
      color: #dbeafe;
    }
    ul { color: #cbd5e1; line-height: 1.6; }
    button {
      border: 0;
      border-radius: 999px;
      background: #3b82f6;
      color: white;
      padding: 12px 18px;
      font-weight: 800;
      cursor: pointer;
    }
    @media (max-width: 800px) {
      .cards { grid-template-columns: 1fr; }
      body { padding: 18px; }
    }
  </style>
</head>
<body>
  <main class="shell">
    <section class="hero">
      <div class="row">
        <div>
          <div class="badge">Portfolio demo for observability migration</div>
          <h1>SignalOps Migration Copilot</h1>
          <p>
            Converts Datadog, Grafana, and Splunk monitoring artifacts into
            Coralogix-style configs with confidence scores, review notes, and
            cost/noise recommendations.
          </p>
        </div>
        <button id="refresh">Run demo conversion</button>
      </div>
      <div class="cards">
        <div class="card"><div class="label">Artifacts converted</div><div class="metric" id="total">-</div></div>
        <div class="card"><div class="label">Avg confidence</div><div class="metric" id="confidence">-</div></div>
        <div class="card"><div class="label">Need review</div><div class="metric" id="review">-</div></div>
      </div>
    </section>
    <section id="results"></section>
  </main>
  <script>
    function escapeHtml(value) {
      return String(value)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
    }
    function renderArtifact(item) {
      const warnings = item.warnings.length
        ? item.warnings.map((warning) => `<li>${escapeHtml(warning)}</li>`).join("")
        : "<li>No warnings.</li>";
      const recommendations = item.optimization_recommendations
        .map((rec) => `<li>${escapeHtml(rec)}</li>`).join("");
      return `
        <article class="artifact">
          <div class="row">
            <div>
              <span class="badge">${escapeHtml(item.source_platform)}</span>
              ${item.review_required ? '<span class="badge warn">human review</span>' : '<span class="badge">ready</span>'}
              <h2>${escapeHtml(item.original_name)}</h2>
            </div>
            <strong>${Math.round(item.confidence * 100)}% confidence</strong>
          </div>
          <p>${escapeHtml(item.documentation)}</p>
          <h2>Converted target</h2>
          <pre>${escapeHtml(JSON.stringify(item.target, null, 2))}</pre>
          <h2>Warnings</h2>
          <ul>${warnings}</ul>
          <h2>Cost/noise recommendations</h2>
          <ul>${recommendations}</ul>
        </article>
      `;
    }
    async function loadDemo() {
      const response = await fetch("/api/v1/migrations/demo");
      const data = await response.json();
      document.getElementById("total").textContent = data.summary.total_artifacts;
      document.getElementById("confidence").textContent = `${Math.round(data.summary.average_confidence * 100)}%`;
      document.getElementById("review").textContent = data.summary.review_required;
      document.getElementById("results").innerHTML = data.results.map(renderArtifact).join("");
    }
    document.getElementById("refresh").addEventListener("click", loadDemo);
    loadDemo();
  </script>
</body>
</html>
"""

