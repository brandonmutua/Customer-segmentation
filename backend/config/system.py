"""Read-only facts about how this API behaves: access, limits and what it stores.

Only values that are safe to publish are returned. No secret, host name, database detail or file path is included.
"""

from rest_framework.response import Response
from rest_framework.views import APIView

from analytics import exports
from django.conf import settings
from predictions import scoring

PERIODS = {"s": "second", "m": "minute", "h": "hour", "d": "day"}


def parse_rate(text) -> dict | None:
    """'120/min' -> {'rate': '120/min', 'requests': 120, 'per': 'minute'}. Unreadable text keeps only the raw rate."""
    if not isinstance(text, str):
        return None
    try:
        number, period = text.split("/")
        requests, per = int(number), PERIODS[period[0].lower()]
    except (ValueError, KeyError, IndexError):
        return {"rate": text}
    return {"rate": text, "requests": requests, "per": per}


def configured_rate(name: str) -> dict | None:
    return parse_rate(settings.REST_FRAMEWORK.get("DEFAULT_THROTTLE_RATES", {}).get(name))


def describe_system() -> dict:
    return {
        "access": {
            "authentication": "none",
            "summary": "Every endpoint can be used without signing in. The data and the models are read-only.",
            "stores_data": False,
            "writes": [
                {
                    "method": "POST",
                    "path": "/api/predictions/score/",
                    "description": "Scores values you send with the stored models. The values are not stored.",
                }
            ],
        },
        "limits": {
            "requests": configured_rate("anon"),
            "downloads": configured_rate("exports"),
            "scoring": configured_rate("scoring"),
            "export_max_rows": exports.max_rows(),
            "score_max_rows": scoring.max_rows(),
            "score_max_body_bytes": scoring.max_body_bytes(),
        },
        "notes": [
            "Each limit applies to one client address separately. When a limit is passed the API answers 429, and the "
            "Retry-After header says how many seconds to wait.",
            "The API has no user accounts, and nothing done in the app changes these limits or any other server setting.",
            "Files you download and rows you send for scoring are built for that request and are not kept.",
        ],
    }


class SystemInfoView(APIView):
    """GET /api/system/ - how the API is open, limited and what it keeps."""

    def get(self, request):
        return Response(describe_system())
