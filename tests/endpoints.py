"""Offline destination checks after the endpoint schema's lexical checks."""

from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network

LAN = tuple(map(ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")))
UNSUITABLE = tuple(map(ip_network, ("0.0.0.0/8", "240.0.0.0/4", "::/96")))


def normalize(address):
    if isinstance(address, IPv6Address):
        if address.scope_id is not None:
            raise ValueError("Scoped address")
        return address.ipv4_mapped or address
    return address


def permitted(address, lan_only):
    if lan_only:
        return any(address in network for network in LAN)
    return not (
        address.is_loopback or address.is_multicast or address.is_link_local
        or any(address in network for network in UNSUITABLE)
    )


def bridge_host(host):
    """Return a normalized IP or DNS name after lexical validation."""
    if host.startswith("["):
        return normalize(IPv6Address(host[1:-1]))
    if host.rsplit(".", 1)[-1][0].isdigit():
        # Includes legacy numeric aliases. Require four canonical octets.
        return IPv4Address(host)
    if len(host) > 253:
        raise ValueError("DNS name too long")
    return host.lower()


def bridge_destination_allowed(endpoint, connection=None, *, lan_only=False):
    """Check a literal/name, optionally with simulated DNS answers and socket peer."""
    scheme, authority = endpoint.split("://")
    host, port = authority.rsplit(":", 1)
    lan_only = lan_only or scheme == "ws"
    try:
        destination = bridge_host(host)
        hostname = isinstance(destination, str)
        if not hostname and not permitted(destination, lan_only):
            return False
        if connection is None:
            return True  # A hostname still needs resolution before use.

        if hostname:
            candidates = {normalize(ip_address(ip)) for ip in connection["resolved"]}
        else:
            candidates = {destination}
        peer = normalize(ip_address(connection["peer"]))
        return (
            peer in candidates and connection["port"] == int(port)
            and all(permitted(ip, lan_only) for ip in candidates)
        )
    except ValueError:
        return False
