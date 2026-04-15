import socket
import ssl

# ── Configuration ──────────────────────────────────────────────────────────────
HOST      = '127.0.0.1'
PORT      = 5555
CERT_FILE = 'cert.pem'   # server's self-signed certificate for verification

# ── SSL context ────────────────────────────────────────────────────────────────

def create_ssl_context():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(CERT_FILE)     # verify server cert
    ctx.check_hostname = False               # self-signed cert: no hostname check
    return ctx


# ── Main client loop ───────────────────────────────────────────────────────────

def start_client():
    ssl_ctx = create_ssl_context()

    raw_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client = ssl_ctx.wrap_socket(raw_sock, server_hostname=HOST)
        client.connect((HOST, PORT))
    except ssl.SSLError as e:
        print(f"[SSL ERROR] Could not establish secure connection: {e}")
        return
    except ConnectionRefusedError:
        print(f"[ERROR] Server not reachable at {HOST}:{PORT}. Is it running?")
        return

    print("=" * 50)
    print("  Secure Seat Booking Client (SSL/TLS)")
    print("=" * 50)
    print("Commands:")
    print("  BOOK <seat>    — book a seat (0–9)")
    print("  CANCEL <seat>  — cancel a booking")
    print("  STATUS         — view all seat availability")
    print("  QUIT           — disconnect")
    print("=" * 50)

    try:
        while True:
            try:
                msg = input(">> ").strip()
            except EOFError:
                break

            if not msg:
                continue

            try:
                client.send(msg.encode())
                response = client.recv(4096).decode()
                print(f"Server:\n{response}\n")
            except (BrokenPipeError, ConnectionResetError, ssl.SSLError) as e:
                print(f"[CONNECTION ERROR] {e}")
                break

            if msg.strip().upper() in ("QUIT", "EXIT"):
                break

    finally:
        client.close()
        print("[DISCONNECTED] Connection closed.")


if __name__ == '__main__':
    start_client()