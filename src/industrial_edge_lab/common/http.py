"""Lab HTTP transport with explicit schemes and no redirects."""

from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    """Never forward headers or data to a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        """Reject redirects to avoid forwarding the request to another URL."""
        return None


def open_http(request: str | Request, timeout: float):
    """Reject local protocols and URLs containing credentials."""
    url = request if isinstance(request, str) else request.full_url
    target = urlsplit(url)
    if (
        target.scheme not in {"http", "https"}
        or not target.hostname
        or target.username is not None
        or target.password is not None
    ):
        raise ValueError("Invalid lab HTTP(S) URL")
    return build_opener(NoRedirect()).open(request, timeout=timeout)
