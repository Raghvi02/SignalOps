"""Sample observability configs for the Migration Copilot demo."""

DATADOG_MONITOR = {
    "name": "Billing API high error rate",
    "type": "query alert",
    "query": "sum(last_5m):sum:trace.fastapi.request.errors{service:billing-api,env:prod}.as_count() / sum:trace.fastapi.request.hits{service:billing-api,env:prod}.as_count() > 0.05",
    "message": "Billing API error rate is above 5% for 5 minutes. Notify @payments-oncall.",
    "tags": ["service:billing-api", "env:prod", "team:payments"],
    "priority": 2,
    "options": {
        "thresholds": {"critical": 0.05, "warning": 0.02},
        "notify_no_data": False,
        "renotify_interval": 30,
    },
}

GRAFANA_DASHBOARD = {
    "title": "Checkout Service Overview",
    "uid": "checkout-overview",
    "panels": [
        {
            "title": "Request rate",
            "type": "timeseries",
            "targets": [
                {
                    "expr": 'sum(rate(http_requests_total{service="checkout-api"}[5m]))',
                    "legendFormat": "requests/sec",
                }
            ],
        },
        {
            "title": "P95 latency",
            "type": "timeseries",
            "targets": [
                {
                    "expr": 'histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket{service="checkout-api"}[5m])) by (le))',
                    "legendFormat": "p95 latency",
                }
            ],
        },
        {
            "title": "Error ratio",
            "type": "stat",
            "targets": [
                {
                    "expr": 'sum(rate(http_requests_total{service="checkout-api",status=~"5.."}[5m])) / sum(rate(http_requests_total{service="checkout-api"}[5m]))',
                    "legendFormat": "5xx ratio",
                }
            ],
        },
    ],
}

SPLUNK_SAVED_SEARCH = {
    "name": "Repeated login failures",
    "search": 'index=prod sourcetype=auth service=auth-service "login failed" | stats count by user, src_ip | where count > 10',
    "description": "Detect repeated failed login attempts by user and source IP.",
    "cron_schedule": "*/5 * * * *",
    "alert_type": "number of events",
    "alert_threshold": 10,
    "severity": "high",
}

