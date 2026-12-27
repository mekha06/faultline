
APPLICATION_SERVICES = (
    "api-gateway",
    "user-service",
    "product-service",
    "order-service",
    "payment-service",
)

MONITORED_SERVICES = (
    *APPLICATION_SERVICES,
    "postgres",
    "redis",
)

MONITOR_INTERVAL_SECONDS = 30

METRIC_CONFIRMATION_CYCLES = 2

RECOVERY_CONFIRMATION_CYCLES = 2

LATENCY_THRESHOLD_MS = 500.0

HTTP_ERROR_RATE_THRESHOLD = 0.01

CPU_THRESHOLD_PERCENT = 80.0


METRIC_RULES = {
    "high_latency": {
        "metric": "average_latency",
        "threshold": LATENCY_THRESHOLD_MS,
        "severity": "high",
        "unit": "ms",
    },
    "elevated_http_errors": {
        "metric": "http_error_rate",
        "threshold": HTTP_ERROR_RATE_THRESHOLD,
        "severity": "high",
        "unit": "requests/sec",
    },
    "high_cpu_usage": {
        "metric": "cpu_usage",
        "threshold": CPU_THRESHOLD_PERCENT,
        "severity": "medium",
        "unit": "%",
    },
}
