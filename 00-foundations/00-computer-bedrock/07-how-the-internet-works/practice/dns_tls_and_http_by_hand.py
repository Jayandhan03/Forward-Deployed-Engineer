"""How the internet works, by hand: a DNS query in raw bytes, an HTTP request over a raw socket, TLS, latency physics.

Typing a URL triggers: DNS (name -> IP) -> TCP handshake -> TLS handshake (encrypted + authenticated) -> HTTP
request/response -> render. Each hop is something you can build in a few lines. Everything here runs OFFLINE:
the DNS answer is a canned packet, the HTTP/TLS server is local.

Needs: pip install cryptography      Run:  python dns_tls_and_http_by_hand.py
"""

import datetime
import socket
import ssl
import struct
import tempfile
import threading
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

# ---------------------------------------------------------------- 1. DNS packet by hand


def build_dns_query(name: str, qtype: int = 1, txid: int = 0x1234) -> bytes:
    header = struct.pack("!HHHHHH", txid, 0x0100, 1, 0, 0, 0)         # id, flags (recursion desired), 1 question
    qname = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"
    return header + qname + struct.pack("!HH", qtype, 1)             # QTYPE (1=A, 28=AAAA, 15=MX), QCLASS IN


def parse_dns_response(data: bytes) -> list[str]:
    txid, flags, qd, an, _, _ = struct.unpack("!HHHHHH", data[:12])
    pos = 12
    while data[pos] != 0:                                              # skip the question's name
        pos += data[pos] + 1
    pos += 5                                                           # null byte + qtype + qclass
    answers = []
    for _ in range(an):
        pos += 2                                                       # name is a compression pointer (0xC00C)
        rtype, _, ttl, rdlen = struct.unpack("!HHIH", data[pos:pos + 10])
        pos += 10
        if rtype == 1:
            answers.append(f"{socket.inet_ntoa(data[pos:pos + 4])} (A, ttl {ttl}s)")
        pos += rdlen
    return answers


# ---------------------------------------------------------------- 2/3. local HTTPS server


def make_self_signed(dirpath: Path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(minutes=1))
            .not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
            .sign(key, hashes.SHA256()))
    cert_path, key_path = dirpath / "cert.pem", dirpath / "key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                           serialization.NoEncryption()))
    return cert_path, key_path


def serve(tls_ctx, ready, box, n_requests=2):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0)); srv.listen()
    box["port"] = srv.getsockname()[1]
    ready.set()
    for _ in range(n_requests):
        raw, _ = srv.accept()
        try:
            conn = tls_ctx.wrap_socket(raw, server_side=True) if tls_ctx else raw
        except ssl.SSLError:
            raw.close(); continue
        with conn:
            req = conn.recv(4096)
            body = b'{"hello":"world"}'
            conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: " + str(len(body)).encode()
                         + b"\r\nConnection: close\r\n\r\n" + body)
            box["request"] = req
    srv.close()


if __name__ == "__main__":
    print("1. DNS: a query is a tiny UDP packet to port 53; the answer maps a name to records")
    q = build_dns_query("api.example.com")
    print(f"   query ({len(q)} bytes): {q.hex(' ')[:70]}...")
    canned = (q[:2] + struct.pack("!HHHHH", 0x8180, 1, 1, 0, 0) + q[12:]
              + b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 300, 4) + socket.inet_aton("93.184.216.34"))
    print("   parsed answer:", parse_dns_response(canned))
    print("   resolution chain: app cache -> OS cache/hosts file -> recursive resolver (ISP/8.8.8.8/corporate) -> root ->")
    print("   .com TLD -> example.com's authoritative server. TTL says how long each layer may cache the answer.")
    print("   local resolution works offline:", socket.getaddrinfo("localhost", 80, proto=socket.IPPROTO_TCP)[0][4])
    print("   FDE habits: 'it works by IP but not by name' = DNS | split-horizon/corporate DNS returns different answers |")
    print("   a changed record can take a TTL to propagate | /etc/hosts or C:\\Windows\\System32\\drivers\\etc\\hosts overrides all.")

    tmp = Path(tempfile.mkdtemp())
    cert, key = make_self_signed(tmp)
    server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_ctx.load_cert_chain(cert, key)

    print("\n2. HTTP is just text over a TCP socket (plain, unencrypted):")
    box, ready = {}, threading.Event()
    threading.Thread(target=serve, args=(None, ready, box, 1), daemon=True).start(); ready.wait()
    with socket.create_connection(("127.0.0.1", box["port"])) as s:
        s.sendall(b"GET /v1/ping HTTP/1.1\r\nHost: localhost\r\nUser-Agent: by-hand\r\nAccept: application/json\r\nConnection: close\r\n\r\n")
        resp = b""
        while chunk := s.recv(4096):
            resp += chunk
    head, _, body = resp.partition(b"\r\n\r\n")
    print("   request line the server saw:", box["request"].split(b"\r\n")[0])
    print("   status line:", head.split(b"\r\n")[0], "| body:", body)

    print("\n3. TLS: the same bytes, but encrypted and the server proves its identity with a certificate")
    box, ready = {}, threading.Event()
    threading.Thread(target=serve, args=(server_ctx, ready, box, 2), daemon=True).start(); ready.wait()
    default_ctx = ssl.create_default_context()                       # verifies cert chain AND hostname (never disable this)
    try:
        with socket.create_connection(("127.0.0.1", box["port"])) as raw:
            default_ctx.wrap_socket(raw, server_hostname="localhost")
    except ssl.SSLCertVerificationError as e:
        print("   default verification REJECTS our self-signed cert:", e.verify_message)
    trusting_ctx = ssl.create_default_context(cafile=str(cert))     # trust exactly this cert (like adding a corporate CA)
    with socket.create_connection(("127.0.0.1", box["port"])) as raw:
        with trusting_ctx.wrap_socket(raw, server_hostname="localhost") as tls:
            print("   after trusting it:", tls.version(), "| cipher:", tls.cipher()[0], "| subject:", dict(x[0] for x in tls.getpeercert()["subject"]))
            tls.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
            print("   encrypted response:", tls.recv(4096).split(b"\r\n")[0])
    print("   TLS = key exchange (ephemeral Diffie-Hellman) + cert chain validated against trusted CAs + symmetric AES-GCM/ChaCha.")
    print("   Customer-site failures: corporate proxy re-signs TLS with its own CA (add it to the trust store, e.g. REQUESTS_CA_BUNDLE /")
    print("   SSL_CERT_FILE), expired cert, wrong hostname, clock skew (cert 'not yet valid'), old TLS version blocked.")

    print("\n4. latency is physics: light in fibre travels ~200,000 km/s (2/3 c)")
    routes = {"same data centre": 0.1, "New York <-> London": 5570, "Mumbai <-> Frankfurt": 6600, "San Francisco <-> Sydney": 11950}
    for name, km in routes.items():
        one_way = km / 200_000 * 1000
        print(f"   {name:26} {km:>8,.1f} km  min RTT {2 * one_way:6.1f} ms (real-world is 1.5-3x that: routing, queuing)")
    print("   A fresh HTTPS request = DNS (1 RTT) + TCP (1 RTT) + TLS 1.3 (1 RTT) + HTTP (1 RTT) = ~4 RTTs before first byte.")
    print("   At 150 ms RTT that is 600 ms of pure waiting. Fixes: keep-alive/connection pooling, HTTP/2-3, CDN/edge close to users,")
    print("   fewer round trips (batch calls), cache DNS. You cannot beat the speed of light; you can only move closer or ask less often.")

    print("\nBig picture: your ISP connects you to the internet = ~100k independent networks (ASes) exchanging routes with BGP;")
    print("a request hops through ~10-20 routers choosing next hops by longest-prefix match. A data centre is rows of servers,")
    print("power, cooling and redundant network. 'The cloud' = someone else's data centres rented by the second.")
    print("Debug order: DNS (nslookup) -> reachability (ping/traceroute) -> port (nc -vz) -> TLS (openssl s_client / curl -v) -> HTTP.")
