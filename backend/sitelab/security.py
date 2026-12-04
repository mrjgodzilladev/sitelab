"""Validate and resolve destinations before opening any connection."""

import asyncio
import ipaddress
import re
import socket
from urllib.parse import urlsplit, urlunsplit


class DestinationError(ValueError):
    pass


def normalize(url: str) -> str:
    if len(url) > 2048 or any(c.isspace() or ord(c) < 32 or c in "\\\x7f" for c in url):
        raise DestinationError("Endereço inválido.")
    try:
        parts = urlsplit(url)
        host = parts.hostname
        if (
            parts.scheme not in {"http", "https"}
            or not host
            or "@" in parts.netloc
            or "%" in host
        ):
            raise ValueError
        if "[" in parts.netloc and not re.fullmatch(
            r"\[[0-9a-fA-F:.]+\](?::[0-9]+)?", parts.netloc
        ):
            raise ValueError
        if parts.netloc.endswith(":"):
            raise ValueError
        port = parts.port or (443 if parts.scheme == "https" else 80)
        if parts.port == 0 or port not in {80, 443}:
            raise ValueError
        try:
            host = str(ipaddress.ip_address(host))
        except ValueError:
            host = host.rstrip(".").encode("idna").decode().lower()
            if len(host) > 253 or not all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", x)
                for x in host.split(".")
            ):
                raise ValueError from None
            if "." not in host or re.fullmatch(
                r"(?:0x[0-9a-f]+|[0-9]+)", host.split(".")[-1]
            ):
                raise ValueError from None
    except (ValueError, UnicodeError) as exc:
        raise DestinationError(
            "Use um endereço HTTP ou HTTPS válido nas portas 80 ou 443."
        ) from exc
    authority = f"[{host}]" if ":" in host else host
    if port != (443 if parts.scheme == "https" else 80):
        authority += f":{port}"
    return urlunsplit((parts.scheme, authority, parts.path or "/", parts.query, ""))


def public_ip(value: str) -> bool:
    ip = ipaddress.ip_address(value)
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            return public_ip(str(ip.ipv4_mapped))
        if ip not in ipaddress.ip_network("2000::/3") or ip.sixtofour or ip.teredo:
            return False
    return ip.is_global and not (
        ip.is_multicast or ip.is_reserved or ip.is_site_local
        if ip.version == 6
        else ip.is_multicast or ip.is_reserved
    )


async def resolve(host: str, port: int) -> tuple[int, str]:
    records = await asyncio.get_running_loop().getaddrinfo(
        host, port, type=socket.SOCK_STREAM
    )
    if not records:
        raise DestinationError("O destino não possui endereços IP.")
    addresses: list[tuple[int, str]] = []
    for family, _, _, _, sockaddr in records:
        address = sockaddr[0]
        if not isinstance(address, str) or not public_ip(address):
            raise DestinationError(
                "O destino resolve para um endereço de rede proibido."
            )
        addresses.append((family, address))
    return addresses[0]
