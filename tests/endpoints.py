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


def permitted(address, plaintext):
    if plaintext:
        return any(address in network for network in LAN)
    return not (
        address.is_loopback or address.is_multicast or address.is_link_local
        or any(address in network for network in UNSUITABLE)
    )


def bridge_destination_allowed(endpoint, connection=None):
    """Check a literal/name, optionally with simulated DNS answers and socket peer."""
    scheme, authority = endpoint.split("://")
    host, port = authority.rsplit(":", 1)
    plaintext = scheme == "ws"
    try:
        if host.startswith("["):
            literal = normalize(IPv6Address(host[1:-1]))
        elif host.rsplit(".", 1)[-1][0].isdigit():
            # Includes legacy numeric aliases. Require four canonical octets.
            literal = IPv4Address(host)
        else:
            if len(host) > 253:
                return False
            literal = None

        if literal is not None and not permitted(literal, plaintext):
            return False
        if connection is None:
            return True  # A hostname still needs resolution before use.

        if literal is None:
            candidates = {normalize(ip_address(ip)) for ip in connection["resolved"]}
        else:
            candidates = {literal}
        peer = normalize(ip_address(connection["peer"]))
        return (
            peer in candidates and connection["port"] == int(port)
            and all(permitted(ip, plaintext) for ip in candidates)
        )
    except ValueError:
        return False
