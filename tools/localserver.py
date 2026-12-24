"""Small shared helpers for the two local servers. They listen on this PC only."""
import os
import socket
from http.server import ThreadingHTTPServer

HOST = "127.0.0.1"


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows "reuse address" would let two programs share one port.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def open_server(handler, first_port, tries=50):
    """Open the first free port from first_port up."""
    for port in range(first_port, min(first_port + tries, 65536)):
        try:
            return LocalServer((HOST, port), handler)
        except OSError:
            continue
    raise SystemExit(f"No free port found from {first_port} up. Try --port with another number.")


def host_allowed(handler):
    """Refuse other host names, so a website cannot reach us with a DNS trick."""
    port = handler.server.server_address[1]
    hosts = handler.headers.get_all("Host") or []
    return len(hosts) == 1 and hosts[0].lower() in (f"{HOST}:{port}", f"localhost:{port}")


def run(server):
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
