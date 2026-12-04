"""Run the production DNS and TCP path against fixtures in an isolated network namespace."""

import asyncio
import os
from pathlib import Path
import socket
import ssl
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from sitelab import fetcher  # noqa: E402
from sitelab.security import DestinationError  # noqa: E402

ADDRESS = "93.184.216.34"
HOST = "sitelab-fixture.example"


class FixtureDNS(asyncio.DatagramProtocol):
    def __init__(self):
        self.a_queries = 0

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, query, peer):
        # Only an uncompressed question from the system resolver is supported.
        end = query.find(b"\0", 12)
        if end < 0 or len(query) < end + 5:
            return
        qtype = int.from_bytes(query[end + 1 : end + 3], "big")
        answer = b""
        if qtype == 1:
            self.a_queries += 1
            ip = ADDRESS if self.a_queries == 1 else "192.0.2.10"
            answer = (
                b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 0, 4) + socket.inet_aton(ip)
            )
        header = query[:2] + struct.pack("!HHHHH", 0x8180, 1, bool(answer), 0, 0)
        self.transport.sendto(header + query[12 : end + 5] + answer, peer)


async def verify(cert: Path, key: Path):
    requests = []
    names = []
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_context.load_cert_chain(cert, key)
    server_context.sni_callback = lambda _socket, name, _context: names.append(name)
    fetcher.TLS = ssl.create_default_context(cafile=str(cert))

    async def page(reader, writer):
        try:
            requests.append(await reader.readuntil(b"\r\n\r\n"))
            writer.write(
                b"HTTP/1.1 302 Found\r\nLocation: /next\r\nContent-Length: 0\r\n\r\n"
            )
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    loop = asyncio.get_running_loop()
    dns, protocol = await loop.create_datagram_endpoint(
        FixtureDNS, local_addr=("127.0.0.1", 53)
    )
    try:
        async with await asyncio.start_server(page, ADDRESS, 443, ssl=server_context):
            try:
                await fetcher.fetch("https://" + HOST + "/")
            except DestinationError as exc:
                if "proibido" not in str(exc):
                    raise
            else:
                raise AssertionError(
                    "O redirecionamento para endereço proibido deveria falhar."
                )
        assert protocol.a_queries == 2
        assert len(requests) == 1
        assert names == [HOST]
        assert requests[0].startswith(b"GET / HTTP/1.1\r\n")
        assert f"host: {HOST}\r\n".encode() in requests[0]
        print(
            "SL-02: DNS real, TCP/TLS no IP validado, Host, SNI e bloqueio no salto posterior verificados."
        )
    finally:
        dns.close()


def namespace(parent):
    assert os.readlink("/proc/self/ns/net") != parent
    assert {name for _, name in socket.if_nameindex()} == {"lo"}
    subprocess.run(["ip", "link", "set", "lo", "up"], check=True)
    subprocess.run(["ip", "address", "add", ADDRESS + "/32", "dev", "lo"], check=True)
    with TemporaryDirectory(prefix="sitelab-dns-") as temp:
        cert, key = Path(temp) / "fixture.pem", Path(temp) / "fixture.key"
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                f"/CN={HOST}",
                "-addext",
                f"subjectAltName=DNS:{HOST}",
                "-out",
                str(cert),
                "-keyout",
                str(key),
            ],
            check=True,
            capture_output=True,
            timeout=10,
        )
        config = Path(temp) / "resolv.conf"
        config.write_text("nameserver 127.0.0.1\noptions timeout:1 attempts:1\n")
        subprocess.run(["mount", "--bind", str(config), "/etc/resolv.conf"], check=True)
        try:
            nss = Path(temp) / "nsswitch.conf"
            nss.write_text("hosts: dns\n")
            subprocess.run(
                ["mount", "--bind", str(nss), "/etc/nsswitch.conf"], check=True
            )
            try:
                asyncio.run(verify(cert, key))
            finally:
                subprocess.run(["umount", "/etc/nsswitch.conf"], check=True)
        finally:
            subprocess.run(["umount", "/etc/resolv.conf"], check=True)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        namespace(sys.argv[1])
    else:
        subprocess.run(
            [
                "unshare",
                "--user",
                "--map-root-user",
                "--mount",
                "--net",
                sys.executable,
                __file__,
                os.readlink("/proc/self/ns/net"),
            ],
            check=True,
        )
