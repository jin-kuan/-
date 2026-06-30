from __future__ import annotations

import ipaddress
import socket


def get_lan_ips() -> list[str]:
    candidates: list[str] = []

    for target in ("8.8.8.8", "1.1.1.1"):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect((target, 80))
            candidates.append(sock.getsockname()[0])
        except OSError:
            pass
        finally:
            sock.close()

    try:
        hostname = socket.gethostname()
        for item in socket.getaddrinfo(hostname, None, socket.AF_INET):
            candidates.append(item[4][0])
    except OSError:
        pass

    usable = []
    seen = set()
    for value in candidates:
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            continue
        if address.is_loopback or address.is_link_local or address.is_unspecified:
            continue
        if value not in seen:
            seen.add(value)
            usable.append(value)

    usable.sort(key=_ip_sort_key)
    return usable or ["127.0.0.1"]


def get_lan_ip() -> str:
    return get_lan_ips()[0]


def _ip_sort_key(value: str) -> tuple[int, str]:
    address = ipaddress.ip_address(value)
    if address.is_private:
        return (0, value)
    return (1, value)
