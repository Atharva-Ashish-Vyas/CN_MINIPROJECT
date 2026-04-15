import socket
import threading
import ssl
import logging
import os

# ── Configuration ──────────────────────────────────────────────────────────────
HOST = '0.0.0.0'
PORT = 5555
NUM_SEATS = 10
CERT_FILE = 'cert.pem'
KEY_FILE  = 'key.pem'

# ── Logging setup ──────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
log = logging.getLogger(__name__)

# ── Shared state ───────────────────────────────────────────────────────────────
seats = [0] * NUM_SEATS   # 0 = free, 1 = booked
lock  = threading.Lock()

# ── Command handlers ───────────────────────────────────────────────────────────

def handle_book(parts):
    """BOOK <seat_number>  →  book a free seat."""
    if len(parts) < 2:
        return "ERROR: usage is BOOK <seat_number>"
    try:
        seat = int(parts[1])
    except ValueError:
        return f"ERROR: seat must be an integer, got '{parts[1]}'"

    with lock:
        if seat < 0 or seat >= NUM_SEATS:
            return f"INVALID_SEAT: valid range is 0–{NUM_SEATS - 1}"
        if seats[seat] == 1:
            return "ALREADY_BOOKED"
        seats[seat] = 1
        return f"SUCCESS: seat {seat} booked"


def handle_cancel(parts):
    """CANCEL <seat_number>  →  cancel an existing booking."""
    if len(parts) < 2:
        return "ERROR: usage is CANCEL <seat_number>"
    try:
        seat = int(parts[1])
    except ValueError:
        return f"ERROR: seat must be an integer, got '{parts[1]}'"

    with lock:
        if seat < 0 or seat >= NUM_SEATS:
            return f"INVALID_SEAT: valid range is 0–{NUM_SEATS - 1}"
        if seats[seat] == 0:
            return "NOT_BOOKED: seat was already free"
        seats[seat] = 0
        return f"CANCELLED: seat {seat} is now free"


def handle_status():
    """STATUS  →  show availability of all seats."""
    with lock:
        status = {
            "seats": {
                str(i): ("BOOKED" if seats[i] else "FREE")
                for i in range(NUM_SEATS)
            },
            "free":   seats.count(0),
            "booked": seats.count(1),
        }
    lines = [f"  Seat {k}: {v}" for k, v in status["seats"].items()]
    summary = f"  Free: {status['free']}  |  Booked: {status['booked']}"
    return "STATUS:\n" + "\n".join(lines) + "\n" + summary


# ── Per-client thread ──────────────────────────────────────────────────────────

def handle_client(conn, addr):
    log.info(f"[CONNECTED] {addr}")
    try:
        while True:
            try:
                data = conn.recv(1024)
            except (ConnectionResetError, ssl.SSLError) as e:
                log.warning(f"[RECV ERROR] {addr}: {e}")
                break

            if not data:
                break   # client closed connection cleanly

            message = data.decode(errors='replace').strip()
            if not message:
                continue

            parts   = message.split()
            command = parts[0].upper()

            if command == "BOOK":
                response = handle_book(parts)
            elif command == "CANCEL":
                response = handle_cancel(parts)
            elif command == "STATUS":
                response = handle_status()
            elif command in ("QUIT", "EXIT"):
                conn.send("BYE".encode())
                break
            else:
                response = f"INVALID_COMMAND: unknown command '{command}'. Try BOOK, CANCEL, STATUS"

            try:
                conn.send(response.encode())
            except (BrokenPipeError, ssl.SSLError) as e:
                log.warning(f"[SEND ERROR] {addr}: {e}")
                break

    except Exception as e:
        log.error(f"[UNEXPECTED ERROR] {addr}: {e}")
    finally:
        conn.close()
        log.info(f"[DISCONNECTED] {addr}")


# ── SSL context ────────────────────────────────────────────────────────────────

def create_ssl_context():
    if not os.path.exists(CERT_FILE) or not os.path.exists(KEY_FILE):
        raise FileNotFoundError(
            f"SSL certificates not found. Run:\n"
            f"  openssl req -x509 -newkey rsa:2048 -keyout {KEY_FILE} "
            f"-out {CERT_FILE} -days 365 -nodes -subj '/CN=localhost'"
        )
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=CERT_FILE, keyfile=KEY_FILE)
    return ctx


# ── Server entry point ─────────────────────────────────────────────────────────

def start_server():
    ssl_ctx = create_ssl_context()

    raw_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    raw_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    raw_sock.bind((HOST, PORT))
    raw_sock.listen(5)

    server = ssl_ctx.wrap_socket(raw_sock, server_side=True)
    log.info(f"[SERVER STARTED] SSL/TLS server listening on {HOST}:{PORT}")

    try:
        while True:
            try:
                conn, addr = server.accept()
            except ssl.SSLError as e:
                log.warning(f"[SSL HANDSHAKE FAILED] {e}")
                continue

            thread = threading.Thread(
                target=handle_client,
                args=(conn, addr),
                daemon=True
            )
            thread.start()
            log.info(f"[ACTIVE CONNECTIONS] {threading.active_count() - 1}")

    except KeyboardInterrupt:
        log.info("[SERVER SHUTDOWN] Ctrl+C received — shutting down.")
    finally:
        server.close()


if __name__ == '__main__':
    start_server()