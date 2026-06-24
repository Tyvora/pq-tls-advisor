"""
Docker lifecycle helpers shared across all experiments.

Design notes:
  - The SERVER runs as a long-lived detached container (one per mode).
  - The CLIENT is ALSO a long-lived container. We run each handshake via
    `docker exec` instead of `docker run --rm`, because spinning up a new
    container per handshake adds hundreds of milliseconds of startup noise
    that would dominate (and invalidate) the actual TLS timing.
  - A persistent client also lets us share a TLS session file between two
    connections on disk, which is what real session resumption requires.
"""

import subprocess
import time
import sys
from pathlib import Path

BASE_IMAGE  = "openquantumsafe/oqs-ossl3"   # upstream OQS OpenSSL image
IMAGE       = "pq-lab:latest"               # our image = base + iproute2/tcpdump
DOCKER_DIR  = Path(__file__).resolve().parent.parent / "docker"
NETWORK     = "pq-lab-net"
SERVER_PORT = 4433
CERT_VOLUME = "pq-lab-certs"
CLIENT_NAME = "pq-lab-client"


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kwargs)


def docker(*args, **kwargs) -> subprocess.CompletedProcess:
    return run(["docker", *args], **kwargs)


# ── Prerequisites ─────────────────────────────────────────────────────────────

def check_prerequisites():
    if run(["docker", "info"]).returncode != 0:
        print("ERROR: Docker is not running.")
        sys.exit(1)
    # Base OQS image must be present (it is large; user pulls it once).
    if docker("image", "inspect", BASE_IMAGE).returncode != 0:
        print(f"ERROR: Base image '{BASE_IMAGE}' not found. Run: docker pull {BASE_IMAGE}")
        sys.exit(1)
    # Build our derived image (adds tc/tcpdump) on first run.
    if docker("image", "inspect", IMAGE).returncode != 0:
        print(f"  Building lab image '{IMAGE}' (adds iproute2 + tcpdump)...")
        result = docker("build", "-t", IMAGE, str(DOCKER_DIR))
        if result.returncode != 0:
            print(f"ERROR: Could not build '{IMAGE}'.\n{result.stderr[-800:]}")
            print("       netem (loss/RTT) and tcpdump require this image.")
            sys.exit(1)
        print(f"  Built '{IMAGE}'.")


# ── Network ───────────────────────────────────────────────────────────────────

def create_network():
    docker("network", "rm", NETWORK)
    result = docker("network", "create", NETWORK)
    if result.returncode != 0:
        print(f"ERROR: Could not create network.\n{result.stderr}")
        sys.exit(1)


def remove_network():
    docker("network", "rm", NETWORK)


# ── Certificates ──────────────────────────────────────────────────────────────

# sig_alg passed to `openssl req -newkey`. Classical = rsa:2048.
# PQ signature algs depend on the OQS provider build; we try in order.
CERT_TYPES = {
    "rsa":     "rsa:2048",
    "mldsa65": "mldsa65",     # ML-DSA-65 (FIPS 204) — primary PQ name in OpenSSL 3.5
    "dilithium3": "dilithium3",  # legacy OQS name, fallback
}


def generate_cert(cert_type: str, sig_alg: str) -> bool:
    """Generate a self-signed cert of the given type into /certs/<cert_type>/.
    Returns True on success (so callers can probe which PQ algs are supported)."""
    result = docker(
        "run", "--rm",
        "-v", f"{CERT_VOLUME}:/certs",
        IMAGE,
        "sh", "-c",
        f"mkdir -p /certs/{cert_type} && "
        f"openssl req -x509 -new -newkey {sig_alg} "
        f"-keyout /certs/{cert_type}/key.pem "
        f"-out /certs/{cert_type}/cert.pem "
        f"-days 365 -nodes -subj /CN=pq-lab-{cert_type} 2>&1"
    )
    return result.returncode == 0


def init_cert_volume():
    docker("volume", "rm", "-f", CERT_VOLUME)
    docker("volume", "create", CERT_VOLUME)


def generate_certs():
    """Generate the default RSA cert used by most experiments."""
    init_cert_volume()
    if not generate_cert("rsa", CERT_TYPES["rsa"]):
        print("ERROR: RSA certificate generation failed.")
        sys.exit(1)


def remove_certs():
    docker("volume", "rm", "-f", CERT_VOLUME)


# ── Server ────────────────────────────────────────────────────────────────────

def start_server(name: str, group: str, cert_type: str = "rsa", extra_args: list[str] = None) -> bool:
    docker("rm", "-f", name)
    cmd = [
        "run", "-d",
        "--name",      name,
        "--network",   NETWORK,
        "--cap-add",   "NET_ADMIN",          # needed for tc/netem and MTU changes
        "-v",          f"{CERT_VOLUME}:/certs",
        IMAGE,
        "openssl", "s_server",
        "-cert",   f"/certs/{cert_type}/cert.pem",
        "-key",    f"/certs/{cert_type}/key.pem",
        "-groups", group,
        "-port",   str(SERVER_PORT),
        "-www",
    ]
    if extra_args:
        cmd += extra_args
    result = docker(*cmd)
    if result.returncode != 0:
        print(f"ERROR: Server '{name}' failed to start.\n{result.stderr}")
        return False
    time.sleep(1.5)
    # sanity: container still up?
    if docker("inspect", "-f", "{{.State.Running}}", name).stdout.strip() != "true":
        logs = docker("logs", name).stdout + docker("logs", name).stderr
        print(f"ERROR: Server '{name}' exited immediately.\n{logs[:500]}")
        return False
    return True


def stop_server(name: str):
    docker("rm", "-f", name)


# ── Client (persistent) ───────────────────────────────────────────────────────

def start_client(name: str = CLIENT_NAME) -> bool:
    docker("rm", "-f", name)
    result = docker(
        "run", "-d",
        "--name",    name,
        "--network", NETWORK,
        "--cap-add", "NET_ADMIN",
        IMAGE,
        "tail", "-f", "/dev/null",
    )
    if result.returncode != 0:
        print(f"ERROR: Client container failed to start.\n{result.stderr}")
        return False
    time.sleep(0.5)
    return True


def stop_client(name: str = CLIENT_NAME):
    docker("rm", "-f", name)


def client_exec(shell_cmd: str, name: str = CLIENT_NAME) -> subprocess.CompletedProcess:
    """Run a shell command inside the persistent client container."""
    return docker("exec", name, "sh", "-c", shell_cmd)


def handshake_succeeded(output: str) -> bool:
    # A COMPLETED TLS handshake prints the session/verify block even when the
    # cert is self-signed (Verify return code: 18, not 0). A FAILED handshake
    # prints a TLS alert / "no shared" instead and none of these markers.
    if any(m in output for m in ("Verify return code:", "SSL-Session:",
                                 "SSL handshake has read", "Negotiated TLS")):
        return True
    return False


# ── Cleanup ───────────────────────────────────────────────────────────────────

def full_cleanup(server_names: list[str]):
    for name in server_names:
        docker("rm", "-f", name)
    stop_client()
    remove_network()
    remove_certs()
