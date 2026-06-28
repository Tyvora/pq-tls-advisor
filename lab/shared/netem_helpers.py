"""
Network emulation helpers using `tc netem` and `ip link` inside containers.

Containers are started with --cap-add NET_ADMIN (see docker_helpers), so these
commands work without --privileged.
"""

from .docker_helpers import docker


def apply_netem(container: str, delay_ms: int = 0, loss_percent: float = 0) -> bool:
    if delay_ms == 0 and loss_percent == 0:
        return True
    cmd = ["tc", "qdisc", "add", "dev", "eth0", "root", "netem"]
    if delay_ms > 0:
        cmd += ["delay", f"{delay_ms}ms"]
    if loss_percent > 0:
        cmd += ["loss", f"{loss_percent}%"]
    result = docker("exec", container, *cmd)
    if result.returncode != 0:
        print(f"  WARNING: netem not applied on '{container}': {result.stderr.strip()}")
        return False
    return True


def clear_netem(container: str):
    """بتحض تاثيرات الشبكه الي عملناها فوق وبترجعها لحالتها الاصليه"""
    docker("exec", container, "tc", "qdisc", "del", "dev", "eth0", "root")


def set_mtu(container: str, mtu: int) -> bool:

    result = docker("exec", container, "ip", "link", "set", "dev", "eth0", "mtu", str(mtu))
    if result.returncode != 0:
        print(f"  WARNING: could not set MTU={mtu} on '{container}': {result.stderr.strip()}")
        return False
    return True
