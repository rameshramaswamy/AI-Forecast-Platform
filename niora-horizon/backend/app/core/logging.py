import logging
import sys
import structlog

def scrubbing_processor(logger, log_method, event_dict):
    """
    Remove sensitive keys from logs before they hit the disk.
    """
    SENSITIVE_KEYS = ["password", "token", "auth", "secret", "api_key"]
    
    for key in event_dict.copy():
        if any(s in key.lower() for s in SENSITIVE_KEYS):
            event_dict[key] = "***REDACTED***"
    return event_dict


def setup_logging(log_level: str = "INFO"):
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        scrubbing_processor
    ]

    if sys.stderr.isatty():
        # Pretty printing for local dev
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(),
        ]
    else:
        # JSON output for Production (Splunk/Datadog)
        processors = shared_processors + [
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ]

    structlog.configure(
        processors=processors,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # Configure Standard Library logging to use Structlog
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=log_level)