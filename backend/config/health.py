from django.http import JsonResponse


def healthz(request):
    """Liveness probe for Docker and hosting platforms.

    It only shows that the process is up and routing works. It deliberately reads no data, so a
    database or model problem is reported by the API endpoints (503), not by this probe.
    """
    return JsonResponse({"status": "ok"})
