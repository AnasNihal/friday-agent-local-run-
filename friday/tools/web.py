"""Secondary web tools retained from the upstream MCP surface."""

import http.client
import ipaddress
import socket
import ssl
import webbrowser
from urllib.parse import quote, urlsplit
from friday.config import config
from friday.tools.browser import _validated_url

MAX_PREVIEW_BYTES = 64 * 1024
MAX_PREVIEW_CHARS = 4_000


class _PinnedHTTPConnection(http.client.HTTPConnection):
    """HTTP connection that never resolves the host a second time."""

    def __init__(self, host: str, port: int, address: str, timeout: float):
        super().__init__(host, port, timeout=timeout)
        self._address = address

    def connect(self) -> None:
        self.sock = socket.create_connection(
            (self._address, self.port), self.timeout, self.source_address
        )


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS connection pinned to an IP while verifying the original hostname."""

    def __init__(self, host: str, port: int, address: str, timeout: float):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._address = address

    def connect(self) -> None:
        raw_socket = socket.create_connection(
            (self._address, self.port), self.timeout, self.source_address
        )
        try:
            self.sock = self._context.wrap_socket(raw_socket, server_hostname=self.host)
        except Exception:
            raw_socket.close()
            raise


def _resolve_public_address(host: str, port: int) -> str | None:
    """Return one validated public address, rejecting mixed or private DNS answers."""
    try:
        try:
            addresses = [ipaddress.ip_address(host)]
        except ValueError:
            records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            addresses = [ipaddress.ip_address(record[4][0]) for record in records]
        if not addresses or not all(address.is_global for address in addresses):
            return None
        return addresses[0].compressed
    except (OSError, ValueError):
        return None


def _request_path(parsed) -> str:
    """Build an origin-form request target; fragments are never sent to servers."""
    path = quote(parsed.path or "/", safe="/%:@!$&'()*+,;=-._~")
    query = quote(parsed.query, safe="/%?:@!$&'()*+,;=-._~")
    return path + (f"?{query}" if query else "")


def _host_header(host: str, port: int, scheme: str) -> str:
    """Format the original authority, including IPv6 brackets when needed."""
    try:
        authority = f"[{ipaddress.ip_address(host).compressed}]" if ":" in host else host
    except ValueError:
        authority = host
    default_port = 443 if scheme == "https" else 80
    return authority if port == default_port else f"{authority}:{port}"


def _fetch_url_target(url: str) -> tuple[str | None, str | None, str | None]:
    """Validate a preview URL against the owner's exact host allowlist."""
    validated = _validated_url(url)
    if not validated:
        return None, "For safety, only valid HTTP(S) URLs can be fetched."
    host = (urlsplit(validated).hostname or "").rstrip(".").casefold()
    allowed_hosts = {
        entry.strip().rstrip(".").casefold()
        for entry in config.fetch_allowed_hosts.split(",")
        if entry.strip()
    }
    if not allowed_hosts:
        return None, "URL previews are disabled. Add trusted hostnames to FETCH_ALLOWED_HOSTS to enable them."
    if host not in allowed_hosts:
        return None, "That host is not listed in FETCH_ALLOWED_HOSTS."
    parsed = urlsplit(validated)
    expected_port = 443 if parsed.scheme.lower() == "https" else 80
    if parsed.port not in (None, expected_port):
        return None, "URL previews only support the standard HTTP and HTTPS ports."
    port = parsed.port or expected_port
    address = _resolve_public_address(host, port)
    if not address:
        return None, "That host does not resolve exclusively to public IP addresses."
    return validated, address, None


def fetch_url(url: str) -> str:
    """Fetch a small text preview from an explicitly supplied HTTP(S) URL."""
    validated, address, error = _fetch_url_target(url)
    if error:
        return error
    try:
        with httpx.stream(
            "GET",
            validated,
            follow_redirects=False,
            trust_env=False,
            timeout=10,
        ) as response:
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
            is_text = content_type.startswith("text/") or content_type in {
                "application/json",
                "application/xml",
                "application/rss+xml",
                "application/atom+xml",
                "application/xhtml+xml",
            } or content_type.endswith("+xml")
            if not is_text:
                return "That URL did not return a supported text content type."
            preview = bytearray()
            truncated = False
            for chunk in response.iter_bytes(8 * 1024):
                remaining = MAX_PREVIEW_BYTES - len(preview)
                preview.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    truncated = True
                    break
            text = bytes(preview).decode(response.encoding or "utf-8", errors="replace")
            truncated = truncated or len(text) > MAX_PREVIEW_CHARS
            result = text[:MAX_PREVIEW_CHARS]
            return result + ("\n[preview truncated]" if truncated else "")
    except httpx.TimeoutException:
        return "The URL preview request timed out."
    except httpx.HTTPStatusError:
        return "The URL did not return a successful response."
    except httpx.RequestError:
        return "Could not connect to the approved URL preview host."


def get_world_finance_news() -> dict:
    """Retained compatibility tool; use public Google News finance RSS."""
    from friday.tools.news import search_web
    result = search_web("world finance markets news")
    result["topic"] = "finance"
    return result


def open_finance_world_monitor() -> dict:
    url = "https://finance.worldmonitor.app/"
    opened = webbrowser.open(url)
    return {"success": bool(opened), "message": "Finance world monitor opened successfully" if opened else "The default browser did not accept the URL.", "url": url}


def register(mcp):
    mcp.tool()(get_world_finance_news)
    mcp.tool()(fetch_url)
    mcp.tool()(open_finance_world_monitor)
