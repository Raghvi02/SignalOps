"""Observability migration helpers.

The converter is intentionally deterministic for the first demo. It shows the
workflow Coralogix teams care about: parse source configs, translate the core
monitoring intent, flag uncertainty, and generate customer-ready notes.
"""

from __future__ import annotations

import re
from typing import Any, Literal

Platform = Literal["datadog", "grafana", "splunk"]

SECRET_KEYS = {
    "api_key",
    "apikey",
    "authorization",
    "auth",
    "client_secret",
    "password",
    "secret",
    "token",
}


def convert_observability_config(platform: Platform, payload: dict[str, Any]) -> dict[str, Any]:
    """Convert a source observability config into a Coralogix-style artifact."""
    sanitized = redact_sensitive_values(payload)
    if platform == "datadog":
        return _convert_datadog_monitor(sanitized)
    if platform == "grafana":
        return _convert_grafana_dashboard(sanitized)
    if platform == "splunk":
        return _convert_splunk_saved_search(sanitized)
    raise ValueError(f"Unsupported platform: {platform}")


def redact_sensitive_values(value: Any) -> Any:
    """Redact obvious secret-bearing fields before rendering or logging configs."""
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            normalized_key = key.lower().replace("-", "_")
            if normalized_key in SECRET_KEYS or any(part in normalized_key for part in SECRET_KEYS):
                redacted[key] = "[REDACTED]"
            else:
                redacted[key] = redact_sensitive_values(item)
        return redacted
    if isinstance(value, list):
        return [redact_sensitive_values(item) for item in value]
    return value


def _convert_datadog_monitor(payload: dict[str, Any]) -> dict[str, Any]:
    query = str(payload.get("query", ""))
    tags = _parse_datadog_tags(payload.get("tags", []))
    service = tags.get("service") or _extract_label(query, "service") or "unknown-service"
    env = tags.get("env") or _extract_label(query, "env") or "unknown"
    threshold = _extract_threshold(query) or _extract_option_threshold(payload) or 0.0
    window = _extract_datadog_window(query) or "5m"

    warnings = _base_warnings(query)
    if ".as_count()" in query:
        warnings.append("Datadog .as_count() was mapped to count-style log aggregation.")
    if not threshold:
        warnings.append("Could not confidently extract a threshold; human review required.")

    target_query = (
        "source logs "
        f"| filter service == '{service}' && env == '{env}' "
        f"| groupby timebucket('{window}') calculate "
        "error_rate = count_if(severity in ['error', 'critical']) / count() "
        f"| filter error_rate > {threshold}"
    )

    target = {
        "kind": "alert",
        "name": payload.get("name", "Converted Datadog monitor"),
        "source_platform": "datadog",
        "query_language": "dataprime_like",
        "query": target_query,
        "condition": {
            "metric": "error_rate",
            "operator": ">",
            "threshold": threshold,
            "window": window,
        },
        "labels": {"service": service, "env": env},
        "severity": _priority_to_severity(payload.get("priority")),
    }

    return _result(
        source_platform="datadog",
        artifact_type="monitor",
        original_name=str(payload.get("name", "Unnamed Datadog monitor")),
        original_query=query,
        target=target,
        warnings=warnings,
        optimization_recommendations=[
            "Keep this alert hot because billing/payment errors are high business value.",
            "Review whether warning threshold 0.02 should create a lower-priority alert or dashboard-only signal.",
            "Route successful request logs to archive/downsample if they are only used as denominator data.",
        ],
    )


def _convert_grafana_dashboard(payload: dict[str, Any]) -> dict[str, Any]:
    panels = payload.get("panels", [])
    converted_panels = []
    warnings = []

    if not isinstance(panels, list):
        panels = []
        warnings.append("Grafana panels were not a list; no panels converted.")

    for index, panel in enumerate(panels, start=1):
        if not isinstance(panel, dict):
            warnings.append(f"Panel {index} was skipped because it was not an object.")
            continue
        targets = panel.get("targets", [])
        expr = ""
        if isinstance(targets, list) and targets and isinstance(targets[0], dict):
            expr = str(targets[0].get("expr", ""))
        if not expr:
            warnings.append(f"Panel {index} has no PromQL expression.")

        converted_panels.append(
            {
                "title": panel.get("title", f"Panel {index}"),
                "visualization": _map_grafana_panel_type(str(panel.get("type", "timeseries"))),
                "source_query_language": "promql",
                "query": expr,
                "notes": _promql_panel_notes(expr),
            }
        )

    target = {
        "kind": "dashboard",
        "name": payload.get("title", "Converted Grafana dashboard"),
        "source_platform": "grafana",
        "panels": converted_panels,
    }

    return _result(
        source_platform="grafana",
        artifact_type="dashboard",
        original_name=str(payload.get("title", "Unnamed Grafana dashboard")),
        original_query=f"{len(converted_panels)} PromQL panel(s)",
        target=target,
        warnings=warnings,
        optimization_recommendations=[
            "Preserve request rate and latency panels for service health validation.",
            "Use the error-ratio panel to validate migrated alerts before enabling notifications.",
            "Consider dashboard variables for service and environment to reduce duplicate dashboards.",
        ],
    )


def _convert_splunk_saved_search(payload: dict[str, Any]) -> dict[str, Any]:
    search = str(payload.get("search", ""))
    service = _extract_splunk_token(search, "service") or "unknown-service"
    index = _extract_splunk_token(search, "index") or "unknown-index"
    threshold = payload.get("alert_threshold") or _extract_where_threshold(search) or 1

    warnings = _base_warnings(search)
    if "| stats" in search:
        warnings.append("Splunk stats aggregation was mapped to groupby/calculate semantics.")
    if "where" in search and not _extract_where_threshold(search):
        warnings.append("Where clause is complex; review converted filter manually.")

    target_query = (
        "source logs "
        f"| filter index == '{index}' && service == '{service}' "
        "| filter message contains 'login failed' "
        "| groupby user, src_ip calculate failures = count() "
        f"| filter failures > {threshold}"
    )

    target = {
        "kind": "alert",
        "name": payload.get("name", "Converted Splunk saved search"),
        "source_platform": "splunk",
        "query_language": "dataprime_like",
        "query": target_query,
        "condition": {
            "metric": "failures",
            "operator": ">",
            "threshold": threshold,
            "window": _cron_to_window(str(payload.get("cron_schedule", "*/5 * * * *"))),
        },
        "labels": {"service": service, "index": index},
        "severity": payload.get("severity", "medium"),
    }

    return _result(
        source_platform="splunk",
        artifact_type="saved_search",
        original_name=str(payload.get("name", "Unnamed Splunk saved search")),
        original_query=search,
        target=target,
        warnings=warnings,
        optimization_recommendations=[
            "Keep auth failure logs searchable for security investigations.",
            "Add source-IP cardinality checks to avoid noisy alerts from scanners.",
            "Archive successful login logs after short hot retention if compliance allows it.",
        ],
    )


def _result(
    *,
    source_platform: str,
    artifact_type: str,
    original_name: str,
    original_query: str,
    target: dict[str, Any],
    warnings: list[str],
    optimization_recommendations: list[str],
) -> dict[str, Any]:
    confidence = max(0.35, round(0.95 - (0.1 * len(warnings)), 2))
    review_required = confidence < 0.8 or bool(warnings)
    return {
        "source_platform": source_platform,
        "artifact_type": artifact_type,
        "original_name": original_name,
        "original_query": original_query,
        "target": target,
        "confidence": confidence,
        "review_required": review_required,
        "warnings": warnings,
        "documentation": _documentation(
            original_name=original_name,
            source_platform=source_platform,
            target=target,
            warnings=warnings,
            review_required=review_required,
        ),
        "optimization_recommendations": optimization_recommendations,
    }


def _documentation(
    *,
    original_name: str,
    source_platform: str,
    target: dict[str, Any],
    warnings: list[str],
    review_required: bool,
) -> str:
    target_name = target.get("name", original_name)
    target_kind = target.get("kind", "artifact")
    status = "requires human review" if review_required else "is ready for validation"
    warning_text = " ".join(warnings) if warnings else "No conversion warnings were generated."
    return (
        f"Converted '{original_name}' from {source_platform} into a Coralogix-style "
        f"{target_kind} named '{target_name}'. The migration {status}. {warning_text} "
        "Validate the converted query against recent telemetry before enabling notifications."
    )


def _parse_datadog_tags(tags: Any) -> dict[str, str]:
    parsed: dict[str, str] = {}
    if not isinstance(tags, list):
        return parsed
    for tag in tags:
        if isinstance(tag, str) and ":" in tag:
            key, value = tag.split(":", 1)
            parsed[key] = value
    return parsed


def _extract_label(query: str, label: str) -> str | None:
    match = re.search(rf"{re.escape(label)}[:=]([A-Za-z0-9_.-]+)", query)
    return match.group(1) if match else None


def _extract_threshold(query: str) -> float | None:
    match = re.search(r">\s*([0-9]*\.?[0-9]+)", query)
    return float(match.group(1)) if match else None


def _extract_option_threshold(payload: dict[str, Any]) -> float | None:
    options = payload.get("options")
    if not isinstance(options, dict):
        return None
    thresholds = options.get("thresholds")
    if not isinstance(thresholds, dict):
        return None
    critical = thresholds.get("critical")
    return float(critical) if isinstance(critical, int | float) else None


def _extract_datadog_window(query: str) -> str | None:
    match = re.search(r"last_(\d+[smhd])", query)
    return match.group(1) if match else None


def _priority_to_severity(priority: Any) -> str:
    if priority == 1:
        return "critical"
    if priority == 2:
        return "high"
    if priority == 3:
        return "medium"
    return "low"


def _map_grafana_panel_type(panel_type: str) -> str:
    if panel_type in {"stat", "gauge", "bargauge"}:
        return "single_value"
    return "timeseries"


def _promql_panel_notes(expr: str) -> str:
    if "histogram_quantile" in expr:
        return "Latency percentile panel; verify histogram bucket labels after migration."
    if "rate(" in expr:
        return "Rate-based panel; validate scrape interval and window size."
    if "/" in expr:
        return "Ratio panel; validate numerator and denominator filters."
    return "PromQL panel preserved for validation."


def _extract_splunk_token(search: str, token: str) -> str | None:
    match = re.search(rf"{re.escape(token)}=([A-Za-z0t 9_.-]+)", search)
    return match.group(1) if match else None


def _extract_where_threshold(search: str) -> int | None:
    match = re.search(r"where\s+\w+\s*>\s*(\d+)", search)
    return int(match.group(1)) if match else None


def _cron_to_window(cron: str) -> str:
    if cron.startswith("*/"):
        minutes = cron.split()[0].removeprefix("*/")
        if minutes.isdigit():
            return f"{minutes}m"
    return "5m"


def _base_warnings(query: str) -> list[str]:
    warnings: list[str] = []
    unsupported = ["rollup(", "anomalies(", "forecast(", "join ", "transaction "]
    for token in unsupported:
        if token in query:
            warnings.append(f"Unsupported or partially supported construct detected: {token.strip()}")
    return warnings

