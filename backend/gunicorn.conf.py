"""Gunicorn settings for the container. Every value can be overridden with an environment variable."""
import logging
import os

bind = os.getenv("GUNICORN_BIND", "0.0.0.0:8000")
workers = int(os.getenv("WEB_CONCURRENCY", "2"))
worker_class = "gthread"
threads = int(os.getenv("GUNICORN_THREADS", "4"))
timeout = int(os.getenv("GUNICORN_TIMEOUT", "120"))
graceful_timeout = 30
worker_tmp_dir = "/dev/shm"  # heartbeat files in memory, as recommended for containers
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("DJANGO_LOG_LEVEL", "info").lower()

# There is deliberately no preload_app. LightGBM and scikit-learn use OpenMP, and a process
# that has run OpenMP code can hang if it later forks workers. Each worker loads the app and
# builds its own cached tables instead.

logger = logging.getLogger("gunicorn.error")


def post_worker_init(worker):
    """Build the cached tables once per worker, before it serves its first request.

    A failure is logged and does not stop the worker: the same tables are built on demand when
    a request needs them, and the endpoints answer 503 until the data is available.
    Set CVI_WARMUP=0 to skip this step.
    """
    if os.getenv("CVI_WARMUP", "1") != "1":
        return

    from django.db import connections

    from analytics import services as analytics
    from clv import services as clv
    from predictions import services as predictions
    from segmentation import kmeans_service
    from segmentation import services as rfm

    steps = [
        ("RFM segmentation", rfm.get_scored_customers),
        ("K-Means segmentation", kmeans_service.get_data),
        ("repeat-purchase predictions",
         lambda: predictions.get_scored_snapshot(predictions.resolve_snapshot(None))),
        ("CLV scores", clv.load_scores),
        ("analytics totals", analytics.olist_totals),
        ("analytics repeat counts", analytics.repeat_counts),
        ("analytics delivery and reviews", analytics.delivery_review_rows),
        ("analytics monthly trend", analytics.monthly_trend),
    ]
    try:
        for name, build in steps:
            try:
                build()
                logger.info("warm-up: %s ready", name)
            except Exception:
                logger.exception("warm-up: %s failed; it will be built on the first request", name)
    finally:
        connections.close_all()  # do not leave an idle database connection on the main thread
import faulthandler
import signal

def post_worker_init(worker):
    # `kill -USR2 <worker pid>` prints every thread's stack to the container logs.
    faulthandler.register(signal.SIGUSR2, all_threads=True)