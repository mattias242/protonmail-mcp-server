"""HTTP mode: the server over Streamable HTTP, protected by an API key.

For clients that cannot start a local program (Perplexity). Meant to run
behind Cloudflare Tunnel and Cloudflare Access: by default the server only
listens on 127.0.0.1 and still requires its own key in every request, so that
nothing reaches the mailbox if the Access rule is missing or wrong (fail-closed).
"""
import hmac
import logging
from contextlib import asynccontextmanager

from . import i18n
from ._sdk import MCPServer, TransportSecuritySettings

logger = logging.getLogger(__name__)

MIN_TOKEN_LENGTH = 32
MCP_PATH = "/mcp"

# Like the SDK's own DNS rebinding protection on localhost; public host names are added
_LOCAL_HOSTS = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
_LOCAL_ORIGINS = ["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"]

_DENIED_BODY = b'{"error": "API-nyckel saknas eller \\u00e4r fel."}'


def require_token(settings) -> str:
    """The API key from PROTONMAIL_HTTP_TOKEN, or ValueError if it is missing or too short."""
    token = settings.http_token.get_secret_value() if settings.http_token is not None else ""
    if not token:
        raise ValueError(
            i18n.t(
                'HTTP-läget kräver PROTONMAIL_HTTP_TOKEN: API-nyckeln som varje anrop måste ha, minst '
                '{MIN_TOKEN_LENGTH} tecken. Skapa en med t.ex. `openssl rand -hex 32`.',
                MIN_TOKEN_LENGTH=MIN_TOKEN_LENGTH,
            )
        )
    if len(token) < MIN_TOKEN_LENGTH:
        raise ValueError(
            i18n.t(
                'PROTONMAIL_HTTP_TOKEN måste vara minst {MIN_TOKEN_LENGTH} tecken (den är {len}). '
                'Skapa en med t.ex. `openssl rand -hex 32`.',
                MIN_TOKEN_LENGTH=MIN_TOKEN_LENGTH,
                len=len(token),
            )
        )
    return token


def parse_allowed_hosts(value: str) -> list[str]:
    """PROTONMAIL_HTTP_ALLOWED_HOSTS as a list of host names (lower case)."""
    hosts = []
    for entry in value.split(","):
        host = entry.strip().lower()
        if not host:
            continue
        if "*" in host or "/" in host or ":" in host or " " in host:
            raise ValueError(
                i18n.t(
                    'Ogiltigt värdnamn i PROTONMAIL_HTTP_ALLOWED_HOSTS: {strip!r}. Ange bara värdnamn, '
                    't.ex. protonmail-mcp.exempel.se (utan https://, port eller *).',
                    strip=entry.strip(),
                )
            )
        hosts.append(host)
    return hosts


class ApiKeyProtected:
    """ASGI app that lets a request through only with the right API key.

    The key is taken from "Authorization: Bearer <key>" or "X-API-Key: <key>"
    and compared in constant time. A refused request gets 401 without reaching
    the MCP server; the log shows which headers were present, never their values.
    """

    def __init__(self, app, token: str) -> None:
        self.app = app
        self._token = token.encode()

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "lifespan" or self._authorized(scope):
            await self.app(scope, receive, send)
            return
        names = sorted({name.decode("latin-1").lower() for name, _ in scope.get("headers", [])})
        logger.warning(
            "Nekade %s %s utan giltig API-nyckel (rubriker: %s)",
            scope.get("method", scope["type"]), scope.get("path", ""), ", ".join(names),
        )
        if scope["type"] != "http":
            await send({"type": "websocket.close", "code": 1008})
            return
        await send({
            "type": "http.response.start",
            "status": 401,
            "headers": [
                (b"content-type", b"application/json"),
                (b"www-authenticate", b"Bearer"),
                (b"content-length", str(len(_DENIED_BODY)).encode()),
            ],
        })
        await send({"type": "http.response.body", "body": _DENIED_BODY})

    def _authorized(self, scope) -> bool:
        ok = False
        for name, value in scope.get("headers", []):
            name = name.lower()
            if name == b"authorization":
                scheme, _, candidate = value.partition(b" ")
                if scheme.lower() != b"bearer":
                    continue
            elif name == b"x-api-key":
                candidate = value
            else:
                continue
            # Every candidate is compared, so that the time does not reveal which one was present
            ok = hmac.compare_digest(candidate.strip(), self._token) or ok
        return ok

    @asynccontextmanager
    async def lifespan(self):
        """Run the inner app's lifespan (the session manager and the server's lifespan)."""
        async with self.app.router.lifespan_context(self.app):
            yield


def build_app(server: MCPServer, settings) -> ApiKeyProtected:
    """The Streamable HTTP app on /mcp behind the API key. ValueError if the settings are not good enough."""
    token = require_token(settings)
    hosts = parse_allowed_hosts(settings.http_allowed_hosts)
    security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=_LOCAL_HOSTS + hosts + [f"{host}:*" for host in hosts],
        allowed_origins=_LOCAL_ORIGINS + [f"https://{host}" for host in hosts],
    )
    app = server.streamable_http_app(
        streamable_http_path=MCP_PATH, transport_security=security, host=settings.http_host
    )
    return ApiKeyProtected(app, token)


def serve(app: ApiKeyProtected, settings) -> None:
    logger.info("HTTP-läget lyssnar på http://%s:%d%s", settings.http_host, settings.http_port, MCP_PATH)
    _serve(app, settings.http_host, settings.http_port)


def _serve(app, host: str, port: int) -> None:  # pragma: no cover - really starts uvicorn
    import uvicorn

    uvicorn.run(app, host=host, port=port, log_level="info")
