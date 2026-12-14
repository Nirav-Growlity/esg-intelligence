from django.conf import settings
from django.http import FileResponse, Http404, HttpRequest


def spa_index(request: HttpRequest) -> FileResponse:
    """Client-side routes (anything not under /api/ or /static/) get the SPA shell."""
    if settings.FRONTEND_DIST is None:
        raise Http404
    return FileResponse((settings.FRONTEND_DIST / "index.html").open("rb"))
