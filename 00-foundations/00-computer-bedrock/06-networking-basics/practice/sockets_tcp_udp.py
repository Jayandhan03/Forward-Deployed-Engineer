"""Networking basics with raw sockets: IP/ports, TCP vs UDP, the stream gotcha, bind addresses, common errors.

A socket = (protocol, IP, port) endpoint. A connection is identified by 4 values: (src ip, src port, dst ip, dst port).
TCP: reliable, ordered BYTE STREAM (handshake, retransmits, congestion control). UDP: unreliable datagrams, no
connection (DNS, video, games, QUIC builds on it). HTTP rides on TCP (or QUIC). All demos use localhost.

Run:  python sockets_tcp_udp.py      (stdlib only)
"""

import ipaddress
import socket
import struct
import threading
import time


def tcp_server(ready: threading.Event, box: dict, handler):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))                            # port 0 = "OS, pick a free port"
    srv.listen()
    box["port"], box["srv"] = srv.getsockname()[1], srv
    ready.set()
    conn, addr = srv.accept()
    box["client_addr"] = addr
    with conn:
        handler(conn)


def start_tcp(handler) -> dict:
    box: dict = {}
    ready = threading.Event()
    threading.Thread(target=tcp_server, args=(ready, box, handler), daemon=True).start()
    ready.wait()
    return box


if __name__ == "__main__":
    print("1. TCP echo: listen -> accept -> recv/send, and the 4-tuple identifying the connection")
    box = start_tcp(lambda c: c.sendall(c.recv(1024).upper()))
    with socket.create_connection(("127.0.0.1", box["port"])) as c:
        c.sendall(b"hello tcp")
        print("   reply:", c.recv(1024), "| client side (ip, ephemeral port):", c.getsockname(), "-> server:", c.getpeername())
    print("   the client's port was assigned by the OS from the ephemeral range (~32768-65535 / 49152-65535)")

    print("\n2. TCP is a STREAM, not messages: send boundaries are not preserved")
    def send_three(conn):
        for part in (b"AAA", b"BBB", b"CCC"):
            conn.sendall(part)
            time.sleep(0.01)
    box = start_tcp(send_three)
    with socket.create_connection(("127.0.0.1", box["port"])) as c:
        time.sleep(0.1)                                   # let all three sends arrive
        print("   three sends, ONE recv:", c.recv(1024), "<- you must frame messages yourself (length prefix, newline, HTTP headers)")

    print("   length-prefixed framing:")
    def framed_server(conn):
        for msg in (b"first", b"second message"):
            conn.sendall(struct.pack("!I", len(msg)) + msg)      # 4-byte big-endian length, then payload
    box = start_tcp(framed_server)
    with socket.create_connection(("127.0.0.1", box["port"])) as c:
        def recv_exact(n):
            buf = b""
            while len(buf) < n:
                chunk = c.recv(n - len(buf))
                if not chunk:
                    raise ConnectionError("closed")
                buf += chunk
            return buf
        msgs = [recv_exact(struct.unpack("!I", recv_exact(4))[0]) for _ in range(2)]
        print("   ", msgs)

    print("\n3. UDP: no connection, no delivery guarantee, message boundaries preserved")
    u_srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u_srv.bind(("127.0.0.1", 0))
    port = u_srv.getsockname()[1]
    u_cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    for part in (b"one", b"two"):
        u_cli.sendto(part, ("127.0.0.1", port))           # fire and forget
    time.sleep(0.05)
    print("   datagrams arrive as separate messages:", u_srv.recvfrom(1024)[0], u_srv.recvfrom(1024)[0])
    u_cli.close(); u_srv.close()
    print("   use UDP when freshness beats completeness (DNS, voice, games) or you build your own reliability (QUIC)")

    print("\n4. the errors you will see in the field:")
    s = socket.socket()
    s.bind(("127.0.0.1", 0)); free_port = s.getsockname()[1]; s.close()          # nobody listening there now
    try:
        socket.create_connection(("127.0.0.1", free_port), timeout=2)
    except (ConnectionRefusedError, TimeoutError) as e:
        print(f"   nothing listening on that port -> {type(e).__name__}. Linux/macOS: instant ConnectionRefusedError (the OS answers RST). Windows retries first, so it can look like a timeout.")
    a = socket.socket(); a.bind(("127.0.0.1", 0)); a.listen()
    b = socket.socket()
    try:
        b.bind(a.getsockname())
    except OSError as e:
        print("   second bind to a used port -> OSError:", e.strerror or e, "(port already in use)")
    a.close(); b.close()
    try:
        socket.create_connection(("10.255.255.1", 80), timeout=0.5)            # unroutable: packets silently dropped
    except (socket.timeout, OSError) as e:
        print(f"   silent drop (firewall / bad route) -> {type(e).__name__}: refused = someone answered; a pure timeout = nobody did (firewall DROP)")

    print("\n5. bind address decides who can reach you:")
    print("   127.0.0.1 = this machine only | 0.0.0.0 = all interfaces (reachable from the network) | a specific LAN ip")
    print("   Docker: a server bound to 127.0.0.1 INSIDE a container is unreachable from outside; bind 0.0.0.0 there.")
    print("   hostname:", socket.gethostname(), "| ports <1024 need privileges on Linux | 65535 ports per IP")

    print("\n6. IP addressing: subnets, CIDR, private ranges (all offline, ipaddress module)")
    net = ipaddress.ip_network("192.168.1.0/24")
    print(f"   {net}: {net.num_addresses} addresses, netmask {net.netmask}, usable hosts {net.num_addresses - 2}, broadcast {net.broadcast_address}")
    print("   192.168.1.77 in subnet?", ipaddress.ip_address("192.168.1.77") in net, "| 10.0.0.5 in subnet?", ipaddress.ip_address("10.0.0.5") in net)
    for ip in ("10.1.2.3", "172.16.0.9", "192.168.0.1", "8.8.8.8", "127.0.0.1", "169.254.1.1"):
        a = ipaddress.ip_address(ip)
        kind = "loopback" if a.is_loopback else "link-local (DHCP failed)" if a.is_link_local else "private (RFC1918, behind NAT)" if a.is_private else "public"
        print(f"   {ip:14} {kind}")
    print("   NAT: many private hosts share one public IP; the router rewrites (ip, port) pairs and remembers the mapping,")
    print("   which is why inbound connections to a laptop don't just work and why you need port forwarding / tunnels.")
    print("   /16 = 65,536 addrs, /24 = 256, /32 = one host. Cloud VPCs are carved into subnets like this.")

    print("\nModel: app (HTTP) -> transport (TCP/UDP + ports) -> internet (IP + routing) -> link (Ethernet/Wi-Fi frames).")
    print("Each layer wraps the one above in its own header (encapsulation). Debug bottom-up: link? IP (ping)? port (nc -vz")
    print("host 443)? TLS? HTTP (curl -v)? Tools: ping, traceroute/tracert, nc, ss/netstat, curl -v, nslookup/dig, Wireshark.")
