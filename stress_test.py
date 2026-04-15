"""
load_test.py — Performance evaluation for the Seat Booking Server.

Spawns multiple concurrent client threads and measures:
  - Average response time per command
  - Throughput (requests / second)
  - Error rate
  - Per-command latency breakdown

Usage:
    python load_test.py [--clients N] [--requests N]
"""

import socket
import ssl
import threading
import time
import argparse
import statistics
from collections import defaultdict

# ── Configuration ──────────────────────────────────────────────────────────────
HOST      = '127.0.0.1'
PORT      = 5555
CERT_FILE = 'cert.pem'

# ── Shared results store ───────────────────────────────────────────────────────
results_lock = threading.Lock()
all_latencies   = []          # latency (seconds) for every successful request
cmd_latencies   = defaultdict(list)
error_count     = 0
success_count   = 0


def ssl_context():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(CERT_FILE)
    ctx.check_hostname = False
    return ctx


def client_worker(client_id: int, num_requests: int):
    """Single client: sends a mix of BOOK / CANCEL / STATUS requests."""
    global error_count, success_count

    ctx = ssl_context()
    try:
        raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        conn = ctx.wrap_socket(raw, server_hostname=HOST)
        conn.connect((HOST, PORT))
    except Exception as e:
        with results_lock:
            error_count += num_requests
        print(f"  [Client {client_id}] Could not connect: {e}")
        return

    # Build a workload mix for this client
    workload = []
    for i in range(num_requests):
        seat = (client_id * num_requests + i) % 10
        if i % 3 == 0:
            workload.append(f"BOOK {seat}")
        elif i % 3 == 1:
            workload.append(f"CANCEL {seat}")
        else:
            workload.append("STATUS")

    for cmd in workload:
        try:
            start = time.perf_counter()
            conn.send(cmd.encode())
            _ = conn.recv(4096)
            elapsed = time.perf_counter() - start

            cmd_name = cmd.split()[0]
            with results_lock:
                all_latencies.append(elapsed)
                cmd_latencies[cmd_name].append(elapsed)
                success_count += 1

        except Exception as e:
            with results_lock:
                error_count += 1
            print(f"  [Client {client_id}] Request error: {e}")

    conn.close()


def run_load_test(num_clients: int, requests_per_client: int):
    print("\n" + "=" * 56)
    print("  Seat Booking Server — Performance Load Test")
    print("=" * 56)
    print(f"  Clients          : {num_clients}")
    print(f"  Requests/client  : {requests_per_client}")
    print(f"  Total requests   : {num_clients * requests_per_client}")
    print("=" * 56)
    print("  Running... (this may take a few seconds)")

    threads = []
    for i in range(num_clients):
        t = threading.Thread(
            target=client_worker,
            args=(i, requests_per_client),
            daemon=True
        )
        threads.append(t)

    wall_start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall_elapsed = time.perf_counter() - wall_start

    # ── Print results ──────────────────────────────────────────────────────────
    total = success_count + error_count
    print("\n" + "─" * 56)
    print("  RESULTS")
    print("─" * 56)

    if all_latencies:
        avg_ms  = statistics.mean(all_latencies)   * 1000
        med_ms  = statistics.median(all_latencies) * 1000
        p95_ms  = sorted(all_latencies)[int(len(all_latencies) * 0.95)] * 1000
        max_ms  = max(all_latencies) * 1000
        min_ms  = min(all_latencies) * 1000

        print(f"  Total time        : {wall_elapsed:.3f} s")
        print(f"  Successful reqs   : {success_count} / {total}")
        print(f"  Failed reqs       : {error_count}")
        print(f"  Throughput        : {success_count / wall_elapsed:.1f} req/s")
        print()
        print(f"  Latency (ms)      min     avg     med     p95     max")
        print(f"  All commands    {min_ms:6.1f}  {avg_ms:6.1f}  {med_ms:6.1f}  {p95_ms:6.1f}  {max_ms:6.1f}")

        for cmd, lats in sorted(cmd_latencies.items()):
            a  = statistics.mean(lats)   * 1000
            m  = statistics.median(lats) * 1000
            p  = sorted(lats)[int(len(lats) * 0.95)] * 1000
            mn = min(lats) * 1000
            mx = max(lats) * 1000
            print(f"  {cmd:<14}  {mn:6.1f}  {a:6.1f}  {m:6.1f}  {p:6.1f}  {mx:6.1f}")

        print()
        error_rate = (error_count / total * 100) if total else 0
        print(f"  Error rate        : {error_rate:.1f}%")
    else:
        print("  No successful requests — is the server running?")

    print("─" * 56 + "\n")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Load test the seat booking server')
    parser.add_argument('--clients',  type=int, default=10,
                        help='Number of concurrent clients (default: 10)')
    parser.add_argument('--requests', type=int, default=20,
                        help='Requests per client (default: 20)')
    args = parser.parse_args()

    run_load_test(args.clients, args.requests)