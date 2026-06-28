"""
Packet capture helpers using tcpdump inside the SERVER container.

Used by the ClientHello/MTU experiment to count how many packets a handshake
takes and to detect fragmentation when the MTU is constrained to 1280.
"""

import time
from .docker_helpers import docker


def start_capture(server_name: str, capture_file: str = "/tmp/cap.pcap", port: int = 4433) -> bool:
    """Start tcpdump detached inside the server container.

    -U (packet-buffered) writes every packet to the file immediately; without it
    tcpdump buffers and a short capture can flush nothing, yielding 0 packets."""
    docker("exec", server_name, "sh", "-c", f"rm -f {capture_file}")
    result = docker(
        "exec", "-d", server_name,
        "sh", "-c",
        f"tcpdump -i eth0 -nn -U -w {capture_file} 'tcp port {port}' 2>/tmp/tcpdump.log"
    )
    time.sleep(1.0)  # let tcpdump bind before traffic starts
    return result.returncode == 0


def stop_capture(server_name: str):
    # tcpdump needs ~1s to drain matched packets from the kernel buffer into the
    # savefile. Stopping sooner yields "received by filter: N / captured: 0"
    # (verified empirically: 0.4s -> 0 packets, 1.0s -> all packets).
    time.sleep(1.0)
    docker("exec", server_name, "pkill", "-INT", "-f", "tcpdump")
    time.sleep(0.8)


def read_packet_lengths(server_name: str, capture_file: str = "/tmp/cap.pcap") -> list[int]:
    """Parse per-packet IP length from the capture. tcpdump prints 'length N'
    at the end of each line for IP packets."""
    res = docker("exec", server_name, "tcpdump", "-r", capture_file, "-nn")
    lengths = []
    for line in res.stdout.splitlines():
        if "length " in line:
            tail = line.rsplit("length ", 1)[1].strip()
            num = tail.split()[0].rstrip(":)")
            try:
                lengths.append(int(num))
            except ValueError:
                pass
    return lengths


def count_packets(server_name: str, capture_file: str = "/tmp/cap.pcap") -> int:
    res = docker("exec", server_name, "sh", "-c",
                 f"tcpdump -r {capture_file} -nn 2>/dev/null | wc -l")
    try:
        return int(res.stdout.strip())
    except ValueError:
        return 0

"""
start_capture يبدأ مراقبة الحزم.

stop_capture يوقف المراقبة.

read_packet_lengths يقرأ أحجام الحزم.

count_packets يعدّ عدد الحزم.
"""