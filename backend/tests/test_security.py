import asyncio
import gzip
import socket
import ssl

import pytest

from sitelab import fetcher
from sitelab.fetcher import BODY_LIMIT, WIRE_LIMIT, Document, fetch, request
from sitelab.security import DestinationError, normalize, public_ip, resolve


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/hosts",
        "https://user@example.com",
        "https://example.com:8443",
        "https://example.com:0",
        "http://127.1",
        "http://2130706433",
        "http://0x7f.0.0.0x1",
        "https://[fe80::1%25eth0]",
        "https://example.com/ a",
    ],
)
def test_url_rejections(url):
    with pytest.raises(DestinationError):
        normalize(url)


def test_normalization():
    assert (
        normalize("HTTPS://BÜCHER.example.:443#fragment")
        == "https://xn--bcher-kva.example/"
    )
    assert normalize("http://[2606:4700:0000::1111]:80") == "http://[2606:4700::1111]/"


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "10.1.0.1",
        "192.168.1.1",
        "100.100.100.200",
        "169.254.169.254",
        "224.0.0.1",
        "240.0.0.0",
        "192.0.2.1",
        "::1",
        "fc00::1",
        "fe80::1",
        "ff02::1",
        "::ffff:127.0.0.1",
        "64:ff9b::a00:1",
        "2002:a00:1::",
    ],
)
def test_rejected_networks(ip):
    assert not public_ip(ip)


def test_dns_rejects_mixed_results(monkeypatch):
    async def check():
        async def getaddrinfo(*args, **kwargs):
            return [
                (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("93.184.216.34", 443)),
                (socket.AF_INET6, socket.SOCK_STREAM, 0, "", ("::1", 443, 0, 0)),
            ]

        monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", getaddrinfo)
        with pytest.raises(DestinationError):
            await resolve("example.com", 443)

    asyncio.run(check())


class Writer:
    def __init__(self):
        self.sent = bytearray()
        self.closed = False

    def write(self, data):
        self.sent.extend(data)

    async def drain(self):
        pass

    def close(self):
        self.closed = True


def test_pinned_tls_and_host():
    async def check():
        writer = Writer()
        calls = []

        async def resolver(host, port):
            calls.append((host, port))
            return socket.AF_INET, "93.184.216.34"

        async def connect(ip, port, **kwargs):
            assert (ip, port) == ("93.184.216.34", 443)
            assert kwargs["flags"] == socket.AI_NUMERICHOST
            assert kwargs["server_hostname"] == "example.com"
            assert kwargs["ssl"].check_hostname
            assert kwargs["ssl"].verify_mode == ssl.CERT_REQUIRED
            reader = asyncio.StreamReader()
            reader.feed_data(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nOK")
            reader.feed_eof()
            return reader, writer

        doc = await request("https://example.com/a?q=1", resolver, connect)
        assert calls == [("example.com", 443)]
        assert doc.body == b"OK" and doc.wire_bytes == 2
        assert b"host: example.com\r\n" in writer.sent
        assert b"GET /a?q=1 HTTP/1.1" in writer.sent
        assert writer.closed

    asyncio.run(check())


@pytest.mark.parametrize("compressed", [False, True])
def test_response_limits(compressed):
    async def check():
        body = (
            gzip.compress(b"a" * (BODY_LIMIT + 1))
            if compressed
            else b"a" * (WIRE_LIMIT + 1)
        )
        writer = Writer()

        async def resolver(*_):
            return socket.AF_INET, "93.184.216.34"

        async def connect(*_, **__):
            reader = asyncio.StreamReader()
            encoding = "gzip" if compressed else "identity"
            reader.feed_data(
                f"HTTP/1.1 200 OK\r\nContent-Length: {len(body)}\r\nContent-Encoding: {encoding}\r\n\r\n".encode()
                + body
            )
            reader.feed_eof()
            return reader, writer

        with pytest.raises(DestinationError):
            await request("http://example.com/", resolver, connect)
        assert writer.closed

    asyncio.run(check())


def test_redirect_scope_and_revalidation():
    async def check():
        visited = []

        async def redirect(url):
            visited.append(url)
            return Document(url, 302, [("location", "https://other.example/")], b"", 0)

        with pytest.raises(DestinationError):
            await fetch(
                "https://example.com/", redirect, allowed_origin="https://example.com/"
            )
        assert visited == ["https://example.com/"]

        async def redirected_transport(url):
            if url == "https://other.example/":
                raise DestinationError("Destino proibido")
            return await redirect(url)

        with pytest.raises(DestinationError, match="proibido"):
            await fetch("https://example.com/", redirected_transport)

    asyncio.run(check())


def test_timeout_cancels_transport(monkeypatch):
    timeout = asyncio.timeout
    monkeypatch.setattr(fetcher.asyncio, "timeout", lambda _: timeout(0.01))

    async def check():
        cleaned = False

        async def slow(_):
            nonlocal cleaned
            try:
                await asyncio.sleep(100)
            finally:
                cleaned = True

        with pytest.raises(TimeoutError):
            await fetch("https://example.com/", slow)
        assert cleaned

    asyncio.run(check())


def test_resolution_is_repeated_for_redirects_and_fails_closed(monkeypatch):
    async def check():
        looked_up = []

        async def fake_dns(host, port, **kwargs):
            looked_up.append(host)
            ip = "93.184.216.34" if len(looked_up) == 1 else "10.1.2.3"
            return [(socket.AF_INET, socket.SOCK_STREAM, 0, "", (ip, port))]

        async def transport(url):
            host = fetcher.urlsplit(url).hostname
            await resolve(host, 443)
            return Document(url, 302, [("location", "/next")], b"", 0)

        monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", fake_dns)
        with pytest.raises(DestinationError):
            await fetch("https://example.com/", transport)
        assert looked_up == ["example.com", "example.com"]

    asyncio.run(check())


def test_tls_handshake_over_isolated_socket_pair(tmp_path, monkeypatch):
    """Use real TLS and h11 over a connected Unix pair with no listening port."""
    import shutil
    import subprocess

    openssl = shutil.which("openssl")
    if not openssl:
        pytest.skip("OpenSSL necessário para gerar o certificado descartável.")
    certificate = tmp_path / "fixture.pem"
    private_key = tmp_path / "fixture.key"
    subprocess.run(
        [
            openssl,
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=fixture.example",
            "-addext",
            "subjectAltName=DNS:fixture.example",
            "-out",
            str(certificate),
            "-keyout",
            str(private_key),
        ],
        check=True,
        capture_output=True,
        timeout=10,
    )
    trusted = ssl.create_default_context(cafile=str(certificate))
    monkeypatch.setattr(fetcher, "TLS", trusted)
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(certificate, private_key)
    names = []
    server_context.sni_callback = lambda _socket, name, _context: names.append(name)

    async def exercise():
        loop = asyncio.get_running_loop()
        requests = []

        async def serve(reader, writer):
            try:
                requests.append(await reader.readuntil(b"\r\n\r\n"))
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nOK")
                await writer.drain()
            finally:
                writer.close()

        async def resolve_fixture(host, port):
            assert host in {"fixture.example", "different.example"}
            assert port == 443
            return socket.AF_INET, "93.184.216.34"

        async def connect_fixture(
            address, port, *, family, flags, ssl, server_hostname
        ):
            assert (address, port, family, flags) == (
                "93.184.216.34",
                443,
                socket.AF_INET,
                socket.AI_NUMERICHOST,
            )
            client, server = socket.socketpair()
            with client, server:
                accepted = asyncio.create_task(
                    loop.connect_accepted_socket(
                        lambda: asyncio.StreamReaderProtocol(
                            asyncio.StreamReader(), serve
                        ),
                        server.dup(),
                        ssl=server_context,
                    )
                )
                try:
                    streams = await asyncio.open_connection(
                        sock=client.dup(),
                        ssl=ssl,
                        server_hostname=server_hostname,
                    )
                    await accepted
                    return streams
                except ssl_module.SSLCertVerificationError:
                    client.close()
                    await asyncio.gather(accepted, return_exceptions=True)
                    raise

        ssl_module = ssl
        async with asyncio.timeout(5):
            result = await request(
                "https://fixture.example/", resolve_fixture, connect_fixture
            )
            assert result.body == b"OK"
            assert b"host: fixture.example\r\n" in requests[0]
            with pytest.raises(ssl.SSLCertVerificationError):
                await request(
                    "https://different.example/", resolve_fixture, connect_fixture
                )
            assert names == ["fixture.example", "different.example"]
            assert len(requests) == 1

    asyncio.run(exercise())


def test_validated_dns_ip_is_used_and_writer_closes_on_cancel(monkeypatch):
    async def scenario():
        queries = 0
        opened = asyncio.Event()
        writer = Writer()

        async def dns(host, port, **_kwargs):
            nonlocal queries
            assert (host, port) == ("cancel.example", 443)
            queries += 1
            address = "93.184.216.34" if queries == 1 else "192.0.2.1"
            return [(socket.AF_INET, socket.SOCK_STREAM, 0, "", (address, port))]

        async def connect(address, port, **kwargs):
            assert (address, port) == ("93.184.216.34", 443)
            assert kwargs["flags"] == socket.AI_NUMERICHOST
            assert kwargs["server_hostname"] == "cancel.example"
            opened.set()
            return asyncio.StreamReader(), writer

        monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", dns)
        task = asyncio.create_task(request("https://cancel.example/", connect=connect))
        await asyncio.wait_for(opened.wait(), 1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert writer.closed
        assert queries == 1

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "headers",
    [
        b"HTTP/1.1 302 Found\r\nLocation: /first\r\nLocation: /second\r\n",
        b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Encoding: identity\r\n",
    ],
)
def test_rejects_ambiguous_transport_headers(headers):
    async def check():
        writer = Writer()

        async def resolver(host, port):
            return socket.AF_INET, "93.184.216.34"

        async def connect(*args, **kwargs):
            reader = asyncio.StreamReader()
            reader.feed_data(headers + b"Content-Length: 0\r\n\r\n")
            reader.feed_eof()
            return reader, writer

        with pytest.raises(DestinationError):
            await request("http://example.com/", resolver, connect)
        assert writer.closed

    asyncio.run(check())


def test_transport_rejects_unsupported_scheme_before_dns():
    async def unexpected(*args, **kwargs):
        pytest.fail("Nenhum acesso à rede deve ocorrer.")

    with pytest.raises(DestinationError):
        asyncio.run(request("ftp://example.com/", unexpected, unexpected))
