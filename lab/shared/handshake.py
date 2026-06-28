"""
Handshake measurement helpers.

Latency is measured with `openssl s_time`, which runs many handshakes inside a
single process and reports how many complete in a fixed wall-clock window; the
per-handshake latency is window / count. This amortises process startup and
avoids the ~40-150 ms docker-exec overhead that would otherwise dominate a ~2 ms
local handshake. s_time has no `-groups` flag, so the client's TLS group is
forced via an OpenSSL config (system_default Groups=...). It exposes `-new`
(full handshake) and `-reuse` (PSK resumption) directly.

One-off handshakes (ClientHello-size probing via -msg, resumption verification)
still run through `docker exec` on the persistent client container; those are
NOT used for latency timing.

Session resumption is REAL: a connection with `-sess_out` captures a TLS 1.3
ticket, and `-sess_in` reuses it; OpenSSL prints "Reused" when PSK resumption
actually engaged (we verify this).

Note: in TLS 1.3 both full and resumed handshakes are 1-RTT, so resumption saves
bytes and CPU, NOT a round-trip.
"""

import time
import re

from .docker_helpers import client_exec, handshake_succeeded, SERVER_PORT

SESSION_FILE = "/tmp/pq_lab_session.pem" #تخزين سيشن من اتصال سابق


def _client_cmd(server: str, group: str,
                sess_in: str = None, sess_out: str = None,
                msg: bool = False) -> str:
    # printf a tiny GET so the -www server replies and sends the TLS 1.3
    # session ticket (needed for -sess_out to actually capture a session).
    #printf 'GET / HTTP/1.0\r\n\r\n' | openssl s_client -connect server:4433 -groups group -ign_eof
    #يعني هي ما بتنفذ بس بتبني امر موجة الاوامر الي بدنا نشلغو
    parts = [
        "printf 'GET / HTTP/1.0\\r\\n\\r\\n' |",
        "openssl s_client",
        f"-connect {server}:{SERVER_PORT}",
        f"-groups {group}",
        "-ign_eof",   # stay open after stdin EOF so the TLS 1.3 session ticket
                      # (sent post-handshake) is received before we close
    ]
    if sess_in:
        parts.append(f"-sess_in {sess_in}")
    if sess_out:
        parts.append(f"-sess_out {sess_out}")
    if msg:
        parts.append("-msg")
    parts.append("2>&1")
    return " ".join(parts)


def timed_handshake(server: str, group: str,
                    sess_in: str = None, sess_out: str = None) -> dict:
    """Run one handshake, return {ok, reused, ms}."""
    cmd = _client_cmd(server, group, sess_in=sess_in, sess_out=sess_out)
    start = time.perf_counter()
    res = client_exec(cmd)
    elapsed_ms = (time.perf_counter() - start) * 1000
    out = res.stdout + res.stderr
    ok = handshake_succeeded(out)
    reused = "Reused" in out
    return {
        "ok":     ok,
        "reused": reused,
        "ms":     round(elapsed_ms, 3) if ok else None,
    }


# ── Latency measurement via openssl s_time ────────────────────────────────────
#
# Timing each handshake by wrapping `docker exec` (or even one `openssl s_client`)
# is dominated by process-startup noise (~40-150 ms), which dwarfs a ~2 ms local
# handshake. Instead we use `openssl s_time`, which performs THOUSANDS of
# handshakes inside ONE process and reports how many completed in a fixed wall
# window — so per-handshake latency = window / count, with the startup cost paid
# once and amortised to nothing.
#
# s_time has no `-groups` flag, so we force the client's TLS group through an
# OpenSSL config (system_default Groups=...). It also has `-new` (full handshake)
# and `-reuse` (PSK resumption) built in — exactly the comparison we need.

STIME_RUNS     = 6   # repeats per condition (each is one s_time window -> a sample)
STIME_DURATION = 5   # seconds per s_time window (more handshakes -> stabler mean)
HS_TIMEOUT     = 10  # generic per-handshake guard (used by timed_handshake paths)
CONF_PATH      = "/tmp/pq_groups.cnf"

_CONN_RE = re.compile(r"(\d+)\s+connections in ([\d.]+) real seconds")


def _set_group_conf(group: str):
    """Write an OpenSSL config forcing the client TLS group, so s_time uses it."""
    conf = ("openssl_conf=pq_init\\n[pq_init]\\nssl_conf=pq_ssl\\n[pq_ssl]\\n"
            "system_default=pq_def\\n[pq_def]\\nGroups=%s\\n" % group)
    client_exec(f"printf '{conf}' > {CONF_PATH}")


def _stime_ms(server: str, stime_mode: str, duration: int) -> float | None:
    """One s_time window. Returns mean ms/handshake, or None on failure."""
    cmd = (f"OPENSSL_CONF={CONF_PATH} timeout {duration + 15} "
           f"openssl s_time -connect {server}:{SERVER_PORT} -{stime_mode} "
           f"-time {duration} 2>&1")
    out = client_exec(cmd).stdout
    m = _CONN_RE.search(out)
    if not m:
        return None
    conns, secs = int(m.group(1)), float(m.group(2))
    return round(secs * 1000 / conns, 3) if conns else None


def measure_latency(server: str, group: str, mode: str,
                    runs: int = STIME_RUNS, duration: int = STIME_DURATION
                    ) -> tuple[list[float], int]:
    """Measure handshake latency with s_time. mode 'full' -> -new, 'resume' -> -reuse.
    Returns (ms_per_handshake_list, failures); each element is one window's mean."""
    _set_group_conf(group)
    stime_mode = "new" if mode == "full" else "reuse"
    vals = []
    for _ in range(runs):
        ms = _stime_ms(server, stime_mode, duration)
        if ms is not None:
            vals.append(ms)
    return vals, runs - len(vals)


def resumption_verified(server: str, group: str) -> bool:
    """One-shot check that PSK resumption actually engages (OpenSSL 'Reused')."""
    probe = timed_handshake(server, group, sess_out=SESSION_FILE)
    if not probe["ok"]:
        return False
    return timed_handshake(server, group, sess_in=SESSION_FILE)["reused"]


# ── ClientHello size via -msg ─────────────────────────────────────────────────

_HEX_RE = re.compile(r"ClientHello[^\n]*?length\s+([0-9a-fA-F]+)", re.IGNORECASE)
_HEX_RE2 = re.compile(r"\[length\s+([0-9a-fA-F]+)\][^\n]*ClientHello", re.IGNORECASE)


def clienthello_size(server: str, group: str) -> int | None:
    """Return the ClientHello handshake message size in bytes (on the wire),
    parsed from `openssl s_client -msg`.

    The `-msg` header line looks like:
        >>> TLS 1.3, Handshake [length 00c1], ClientHello
    where [length] is the FULL handshake message size (4-byte header + body),
    so it is used as-is. If only the raw hex body is found we parse the 24-bit
    length field (01 = ClientHello type, next 3 bytes = body length) and add the
    4-byte header to match the on-wire size."""
    cmd = _client_cmd(server, group, msg=True)
    out = client_exec(cmd).stdout

    for rx in (_HEX_RE2, _HEX_RE):
        m = rx.search(out)
        if m:
            return int(m.group(1), 16)   # header [length] = full message size

    # Fallback: find a hex-dump line beginning the ClientHello message.
    # Framing: 01 (HandshakeType=ClientHello) LL LL LL (24-bit body length)
    for line in out.splitlines():
        toks = line.strip().split()
        if len(toks) >= 4 and toks[0].lower() == "01" and all(
            len(t) == 2 for t in toks[:4]
        ):
            try:
                body = int(toks[1] + toks[2] + toks[3], 16)
                return body + 4
            except ValueError:
                continue
    return None
