"""Bounded HTTP/1.1 transport with address pinning and verified TLS."""

import asyncio
import socket
import ssl
import time
import zlib
from dataclasses import dataclass
from urllib.parse import quote, urljoin, urlsplit

import h11

from .security import DestinationError, normalize, resolve

WIRE_LIMIT = 1_000_000
BODY_LIMIT = 2_000_000
REDIRECTS = {301, 302, 303, 307, 308}
TLS = ssl.create_default_context()


@dataclass
class Document:
    url: str
    status: int
    headers: list[tuple[str, str]]
    body: bytes
    wire_bytes: int
    elapsed_ms: float = 0
    redirects: tuple[tuple[int, str], ...] = ()

    def header(self, name: str) -> str:
        return ", ".join(value for key, value in self.headers if key == name)


async def request(
    url: str, resolver=resolve, connect=asyncio.open_connection
) -> Document:
    url = normalize(url)
    parts = urlsplit(url)
    secure = parts.scheme == "https"
    port = parts.port or (443 if secure else 80)
    host = parts.hostname
    if host is None:
        raise DestinationError("O destino não possui hostname.")
    family, address = await resolver(host, port)
    reader, writer = await connect(
        address,
        port,
        family=family,
        flags=socket.AI_NUMERICHOST,
        ssl=TLS if secure else None,
        server_hostname=host if secure else None,
    )
    try:
        conn = h11.Connection(h11.CLIENT, max_incomplete_event_size=32768)
        target = quote(parts.path, safe="/%:@!$&'()*+,;=-._~")
        if parts.query:
            target += "?" + quote(parts.query, safe="/?%:@!$&'()*+,;=-._~")
        writer.write(
            conn.send(
                h11.Request(
                    method="GET",
                    target=target,
                    headers=[
                        ("host", parts.netloc),
                        ("connection", "close"),
                        ("user-agent", "SiteLab"),
                        ("accept-encoding", "gzip"),
                        ("accept", "text/html, application/xhtml+xml, */*;q=0.1"),
                    ],
                )
            )
        )
        writer.write(conn.send(h11.EndOfMessage()))
        await writer.drain()
        headers = []
        status = 0
        body = bytearray()
        wire = 0
        received = 0
        decoder = None
        while True:
            event = conn.next_event()
            if event is h11.NEED_DATA:
                chunk = await reader.read(16384)
                received += len(chunk)
                if received > WIRE_LIMIT + 65536:
                    raise DestinationError("A resposta excedeu o limite de transporte.")
                conn.receive_data(chunk)
            elif isinstance(event, h11.Response):
                status = event.status_code
                if (
                    len(event.headers) > 100
                    or sum(len(k) + len(v) for k, v in event.headers) > 32768
                ):
                    raise DestinationError("Cabeçalhos acima do limite.")
                headers = [
                    (k.decode("ascii"), v.decode("latin-1")) for k, v in event.headers
                ]
                if status in REDIRECTS:
                    if sum(key == "location" for key, _ in headers) > 1:
                        raise DestinationError("Redirecionamento HTTP ambíguo.")
                    break
                encoding = ", ".join(
                    value for key, value in headers if key == "content-encoding"
                ).lower() or "identity"
                if encoding == "gzip":
                    decoder = zlib.decompressobj(31)
                elif encoding != "identity":
                    raise DestinationError("Codificação da resposta sem suporte.")
            elif isinstance(event, h11.Data):
                wire += len(event.data)
                if wire > WIRE_LIMIT:
                    raise DestinationError(
                        "A resposta excedeu o limite de transferência."
                    )
                remaining = BODY_LIMIT - len(body)
                body.extend(
                    decoder.decompress(event.data, remaining + 1)
                    if decoder
                    else event.data
                )
                if len(body) > BODY_LIMIT:
                    raise DestinationError("O conteúdo descomprimido excedeu o limite.")
            elif isinstance(event, h11.EndOfMessage):
                if decoder and (not decoder.eof or decoder.unused_data):
                    raise DestinationError("Resposta gzip inválida.")
                break
            elif isinstance(event, h11.ConnectionClosed) or event is h11.PAUSED:
                raise DestinationError("O servidor encerrou a resposta.")
        return Document(url, status, headers, bytes(body), wire)
    finally:
        writer.close()


async def fetch(
    url: str, transport=request, allowed_origin: str | None = None, permit=None
) -> Document:
    start = time.monotonic()
    redirects: list[tuple[int, str]] = []
    async with asyncio.timeout(15):
        current = normalize(url)
        for _ in range(6):
            if (
                allowed_origin
                and urlsplit(current).netloc != urlsplit(allowed_origin).netloc
            ):
                raise DestinationError("Redirecionamento fora da origem permitida.")
            if (
                allowed_origin
                and urlsplit(current).scheme != urlsplit(allowed_origin).scheme
            ):
                raise DestinationError("Redirecionamento fora da origem permitida.")
            if permit is not None and not permit(current):
                raise DestinationError("Destino fora do escopo ou da política robots.")
            try:
                document = await transport(current)
            except (h11.ProtocolError, zlib.error):
                raise DestinationError("Resposta HTTP inválida.") from None
            location = document.header("location")
            if document.status not in REDIRECTS or not location:
                document.elapsed_ms = round((time.monotonic() - start) * 1000, 1)
                document.redirects = tuple(redirects)
                return document
            redirects.append((document.status, current))
            current = normalize(urljoin(current, location))
        raise DestinationError("Limite de redirecionamentos atingido.")
