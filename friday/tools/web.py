"""Secondary web tools retained from the upstream MCP surface."""

import http.client
import ipaddress
import socket
import ssl
import webbrowser
import codecs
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
        if not addresses or any(
            not address.is_global or getattr(address, "scope_id", None)
            for address in addresses
        ):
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


def _is_text_content_type(content_type: str) -> bool:
    """Accept textual media types commonly used for documentation and feeds."""
    media_type = content_type.split(";", 1)[0].strip().lower()
    return media_type.startswith("text/") or media_type in {
        "application/json",
        "application/xml",
        "application/rss+xml",
        "application/atom+xml",
        "application/xhtml+xml",
    } or media_type.endswith("+xml")


def _fetch_url_target(url: str) -> tuple[str | None, str | None, str | None]:
    """Validate a preview URL against the owner's exact host allowlist."""
    validated = _validated_url(url)
    if not validated:
        return None, None, "For safety, only valid HTTP(S) URLs can be fetched."
    host = (urlsplit(validated).hostname or "").rstrip(".").casefold()
    allowed_hosts = {
        entry.strip().rstrip(".").casefold()
        for entry in config.fetch_allowed_hosts.split(",")
        if entry.strip()
    }
    if not allowed_hosts:
        return None, None, "URL previews are disabled. Add trusted hostnames to FETCH_ALLOWED_HOSTS to enable them."
    if host not in allowed_hosts:
        return None, None, "That host is not listed in FETCH_ALLOWED_HOSTS."
    parsed = urlsplit(validated)
    expected_port = 443 if parsed.scheme.lower() == "https" else 80
    if parsed.port not in (None, expected_port):
        return None, None, "URL previews only support the standard HTTP and HTTPS ports."
    port = parsed.port or expected_port
    address = _resolve_public_address(host, port)
    if not address:
        return None, None, "That host does not resolve exclusively to public IP addresses."
    return validated, address, None


def fetch_url(url: str) -> str:
    """Fetch a small text preview from an explicitly supplied HTTP(S) URL."""
    validated, address, error = _fetch_url_target(url)
    if error:
        return error
    parsed = urlsplit(validated)
    host = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    connection_type = _PinnedHTTPSConnection if parsed.scheme.lower() == "https" else _PinnedHTTPConnection
    connection = connection_type(host, port, address, config.fetch_connect_timeout)
    try:
        connection.request(
            "GET",
            _request_path(parsed),
            headers={
                "Host": _host_header(host, port, parsed.scheme.lower()),
                "User-Agent": "FRIDAY-local/1.0",
                "Accept": "text/*, application/json, application/xml, application/*+xml",
                "Accept-Encoding": "identity",
                "Connection": "close",
            },
        )
        if connection.sock:
            connection.sock.settimeout(config.fetch_read_timeout)
        response = connection.getresponse()
        if response.status < 200 or response.status >= 300:
            return "The URL did not return a successful response."
        content_encoding = response.getheader("Content-Encoding", "identity").strip().lower()
        if content_encoding not in {"", "identity"}:
            return "That URL returned an unsupported content encoding."
        if not _is_text_content_type(response.getheader("Content-Type", "")):
            return "That URL did not return a supported text content type."
        preview = response.read(MAX_PREVIEW_BYTES + 1)
        truncated = len(preview) > MAX_PREVIEW_BYTES
        charset = response.headers.get_content_charset() or "utf-8"
        try:
            codecs.lookup(charset)
        except LookupError:
            charset = "utf-8"
        text = preview[:MAX_PREVIEW_BYTES].decode(charset, errors="replace")
        truncated = truncated or len(text) > MAX_PREVIEW_CHARS
        result = text[:MAX_PREVIEW_CHARS]
        return result + ("\n[preview truncated]" if truncated else "")
    except (socket.timeout, TimeoutError):
        return "The URL preview request timed out."
    except http.client.HTTPException:
        return "The URL did not return a successful response."
    except (OSError, ssl.SSLError):
        return "Could not connect to the approved URL preview host."
    finally:
        connection.close()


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
