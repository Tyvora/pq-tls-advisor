#!/usr/bin/env python3
"""
StarShield — PQ-TLS Problem-Mitigation Matrix Generator
Outputs: problems_matrix.json, problems_matrix.csv, problems_matrix.pdf
"""

import json
import csv
import os
from pathlib import Path
from collections import defaultdict

# ─────────────────────────────────────────────────────────────────────────────
# DATASET  (one dict = one mitigation strategy for one problem in one mode)
# ─────────────────────────────────────────────────────────────────────────────
MATRIX = [

    # =========================================================================
    # DEPLOYMENT MODE 1: Classical TLS 1.3
    # =========================================================================

    # Problem 1 — Middlebox Incompatibility
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "Middlebox Incompatibility",
        "problem_category": "Compatibility",
        "root_cause": (
            "Legacy middleboxes (corporate proxies, AV products, DPI appliances) assume fixed "
            "TLS extension ordering, specific version values, and ChangeCipherSpec presence. "
            "TLS 1.3 changes (version 0x0304, restructured handshake) caused silent failures "
            "or connection drops in deployed equipment."
        ),
        "mitigation_name": "GREASE — Generate Random Extensions And Sustain Extensibility",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Detects ossified implementations early but does not prevent them. "
            "Reveals breakage before a rollout reaches all users. "
            "Does not protect against middleboxes that silently drop unknown values."
        ),
        "source": "RFC 8701",
    },
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "Middlebox Incompatibility",
        "problem_category": "Compatibility",
        "root_cause": (
            "Same as above. Middleboxes inspect the legacy_session_id field and "
            "ChangeCipherSpec message to fingerprint TLS versions."
        ),
        "mitigation_name": "Middlebox Compatibility Mode (fake session_id + ChangeCipherSpec)",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Disguises TLS 1.3 as a resumed TLS 1.2 session. Adds a few bytes per handshake. "
            "Widely supported. Does not address every middlebox failure mode."
        ),
        "source": "RFC 8446 Appendix D.4",
    },
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "Middlebox Incompatibility",
        "problem_category": "Compatibility",
        "root_cause": "Middleboxes have heterogeneous failure modes requiring gradual exposure.",
        "mitigation_name": "Staged Rollout / Canary Deployment",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Limits blast radius of incompatibilities. Slows adoption and delays PQ migration. "
            "Requires telemetry infrastructure to detect failures."
        ),
        "source": "Cloudflare blog — Why TLS 1.3 isn't in browsers yet",
    },

    # Problem 2 — Large Certificate Chains
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "Large Certificate Chains",
        "problem_category": "Certificate",
        "root_cause": (
            "X.509 certificate chains with root + intermediate + leaf can exceed 4–6 KB. "
            "On constrained links this dominates handshake bytes and may trigger TCP "
            "fragmentation or QUIC anti-amplification limits."
        ),
        "mitigation_name": "TLS Certificate Compression (zlib / brotli / zstd)",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Reduces certificate bytes by 30–50% (brotli). Requires both endpoints to "
            "negotiate the extension. Adds compression/decompression CPU cost. "
            "Only works in TLS 1.3 where the Certificate message is encrypted."
        ),
        "source": "RFC 8879",
    },
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "Large Certificate Chains",
        "problem_category": "Certificate",
        "root_cause": "Clients repeatedly receive the same certificate chain from the same server.",
        "mitigation_name": "TLS Cached Information Extension",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Eliminates redundant certificate transfer on repeat connections. "
            "Requires client to maintain a certificate cache. "
            "Cache invalidation on certificate renewal adds complexity."
        ),
        "source": "RFC 7924",
    },
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "Large Certificate Chains",
        "problem_category": "Certificate",
        "root_cause": "Unnecessary intermediate certificates included in the chain by the server.",
        "mitigation_name": "Certificate Chain Minimization",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Reduces bytes with no protocol change. Requires server operator discipline. "
            "Some clients may fail if they cannot build the chain from local trust stores."
        ),
        "source": "Let's Encrypt / Cloudflare deployment guidance",
    },
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "Large Certificate Chains",
        "problem_category": "Certificate",
        "root_cause": "Clients must fetch OCSP responses to validate revocation status, adding latency.",
        "mitigation_name": "OCSP Stapling",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Server pre-fetches and staples OCSP response, eliminating client round-trip. "
            "Adds bytes to the handshake. Server must refresh staple before expiry."
        ),
        "source": "RFC 6961",
    },

    # Problem 3 — ClientHello Size Sensitivity
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "ClientHello Size Sensitivity",
        "problem_category": "Compatibility",
        "root_cause": (
            "Some server implementations or middleboxes fail when the ClientHello reaches "
            "specific byte boundaries (commonly around 256 or 512 bytes), a form of "
            "implementation bug that is difficult to predict."
        ),
        "mitigation_name": "ClientHello Padding Extension",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Intentionally pads ClientHello to avoid problematic size thresholds. "
            "Increases first-flight bytes for all connections, even those that would not fail."
        ),
        "source": "RFC 7685",
    },

    # Problem 4 — Full-Handshake Latency
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "Full-Handshake Latency",
        "problem_category": "Latency",
        "root_cause": (
            "TLS 1.3 requires 1 RTT before application data for new connections. "
            "On high-latency links (mobile WAN, satellite), this adds hundreds of milliseconds."
        ),
        "mitigation_name": "Session Resumption via PSK (Pre-Shared Key)",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Reduces handshake to 1-RTT or 0-RTT on reconnection. "
            "Only helps returning connections. PSK must be securely stored."
        ),
        "source": "RFC 8446 §2.2",
    },
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "Full-Handshake Latency",
        "problem_category": "Latency",
        "root_cause": "Same as above — repeated full handshakes on high-RTT links.",
        "mitigation_name": "0-RTT Early Data",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Sends application data in the first flight with zero RTT overhead. "
            "Early data lacks forward secrecy and is vulnerable to replay attacks. "
            "Must only be used with idempotent requests (HTTP GET, not POST)."
        ),
        "source": "RFC 8446 §2.3",
    },

    # Problem 5 — 0-RTT Replay Risk
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "0-RTT Replay Attack Risk",
        "problem_category": "Security",
        "root_cause": (
            "Early data keys derive solely from PSK without fresh key exchange, "
            "so an attacker can record and replay the early data flight."
        ),
        "mitigation_name": "Server-side anti-replay (single-use session tickets)",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Prevents replay but requires server to maintain state (replay cache). "
            "Distributed deployments must share state across nodes, adding complexity."
        ),
        "source": "RFC 8446 §8",
    },
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "0-RTT Replay Attack Risk",
        "problem_category": "Security",
        "root_cause": "Application layer does not enforce idempotency of early data requests.",
        "mitigation_name": "Application-layer idempotency enforcement",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Works regardless of TLS layer. Requires application design discipline. "
            "Not universally applicable (e.g., payment endpoints)."
        ),
        "source": "Cloudflare / Akamai early data deployment guides",
    },

    # Problem 6 — QUIC Anti-Amplification
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "QUIC Anti-Amplification Pressure",
        "problem_category": "Network / QUIC",
        "root_cause": (
            "QUIC servers may send at most 3× the bytes received from the client before "
            "address validation completes (RFC 9000 §8.1). Certificate chain + handshake "
            "messages can exceed this budget and force a wait."
        ),
        "mitigation_name": "Certificate Compression + QUIC Address Validation Token",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Compression reduces cert bytes. Tokens from prior sessions allow server to skip "
            "anti-amplification limit on returning clients. First connection still limited."
        ),
        "source": "RFC 8879; RFC 9000 §8.1",
    },
    {
        "deployment_mode": "Classical TLS 1.3",
        "problem": "QUIC Anti-Amplification Pressure",
        "problem_category": "Network / QUIC",
        "root_cause": "Server cannot send full handshake before client address is validated.",
        "mitigation_name": "QUIC Retry Mechanism",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Server sends a Retry packet to validate client address before proceeding. "
            "Adds one RTT to the first connection. Eliminates amplification concern "
            "at the cost of latency."
        ),
        "source": "RFC 9000 §8.1.2",
    },

    # =========================================================================
    # DEPLOYMENT MODE 2: Hybrid TLS 1.3
    # =========================================================================

    # Problem 1 — ClientHello Inflation / MTU Fragmentation
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "ClientHello Inflation and MTU Fragmentation",
        "problem_category": "MTU / Fragmentation",
        "root_cause": (
            "Combining X25519 (32-byte pubkey) with ML-KEM-768 (1184-byte pubkey) adds "
            "~1088 bytes to the ClientHello key_share extension. Cloudflare measured that "
            "hybrid handshakes add ~1088 bytes and 10–20 ms median latency. The total "
            "ClientHello may exceed typical MTU (1280–1500 bytes), causing TCP segmentation "
            "or DTLS fragmentation."
        ),
        "mitigation_name": "Use a single standardized hybrid named group (X25519MLKEM768)",
        "mitigation_status": "IETF Draft",
        "tradeoffs": (
            "Reduces key_share to one group, keeping ClientHello as small as possible. "
            "Loses algorithm agility — if the server does not support this group, a "
            "HelloRetryRequest (HRR) is needed, adding 1 RTT."
        ),
        "source": "draft-ietf-tls-ecdhe-mlkem-05",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "ClientHello Inflation and MTU Fragmentation",
        "problem_category": "MTU / Fragmentation",
        "root_cause": "Sending multiple speculative key shares bloats the ClientHello further.",
        "mitigation_name": "Avoid multiple speculative key shares in ClientHello",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Minimizes ClientHello size. Requires a second round-trip if the server's "
            "preference differs. Must be balanced against HRR-avoidance goals."
        ),
        "source": "draft-ietf-uta-pqc-app-00; AWS PQ-TLS deployment notes",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "ClientHello Inflation and MTU Fragmentation",
        "problem_category": "MTU / Fragmentation",
        "root_cause": "Path MTU may be as small as 1280 bytes (IPv6 minimum) or 576 bytes (IPv4 minimum).",
        "mitigation_name": "Path MTU Discovery and TCP MSS tuning",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Allows the OS to discover the actual path MTU and segment accordingly. "
            "Does not reduce handshake bytes; only affects how they are transmitted. "
            "PMTUD can be blocked by firewalls that drop ICMP."
        ),
        "source": "RFC 8899 (DPLPMTUD); Cloudflare network engineering posts",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "ClientHello Inflation and MTU Fragmentation",
        "problem_category": "MTU / Fragmentation",
        "root_cause": "QUIC sends TLS ClientHello inside QUIC Initial packets, which are also size-limited.",
        "mitigation_name": "QUIC multi-packet Initial handling",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "QUIC supports multi-packet Initial flights natively (RFC 9000). "
            "Increases attack surface for amplification and requires all Initial packets "
            "to arrive before handshake can complete."
        ),
        "source": "RFC 9000 §12.2; RFC 9001",
    },

    # Problem 2 — Middlebox Rejection
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Middlebox Rejection of Large Key Shares",
        "problem_category": "Compatibility",
        "root_cause": (
            "DPI firewalls, load balancers with small buffer defaults, and IDS appliances "
            "may classify an unusually large key_share extension as malformed or suspicious "
            "and drop the connection silently."
        ),
        "mitigation_name": "GREASE for unknown extension values",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Trains servers and middleboxes to tolerate unknown values. "
            "Does not fix middleboxes that already reject large messages."
        ),
        "source": "RFC 8701",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Middlebox Rejection of Large Key Shares",
        "problem_category": "Compatibility",
        "root_cause": "Middlebox park is heterogeneous; testing before full rollout is necessary.",
        "mitigation_name": "Staged Rollout with telemetry-based failure detection",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Limits user impact during rollout. Requires robust error telemetry. "
            "Slows adoption. Cloudflare used this approach when deploying hybrid X25519+Kyber."
        ),
        "source": "Cloudflare blog — State of the post-quantum Internet 2025",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Middlebox Rejection of Large Key Shares",
        "problem_category": "Compatibility",
        "root_cause": "Some clients fall back to classical on handshake failure, nullifying PQ protection.",
        "mitigation_name": "Controlled fallback policy (no silent downgrade to classical)",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Prevents silent stripping of PQ protection. "
            "May cause connection failure for users behind broken middleboxes. "
            "Trade-off between availability and security."
        ),
        "source": "draft-ietf-tls-hybrid-design-16; AWS s2n-tls documentation",
    },

    # Problem 3 — Increased Handshake Computation
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Increased Handshake Computation",
        "problem_category": "Performance",
        "root_cause": (
            "ML-KEM adds key generation, encapsulation, and decapsulation operations "
            "on top of ECDHE. Although ML-KEM is fast (microseconds on modern hardware), "
            "this matters on constrained devices and high-throughput servers."
        ),
        "mitigation_name": "Optimized ML-KEM libraries (OpenSSL 3.5, AWS s2n-tls, OQS-Provider)",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "OpenSSL 3.5 (LTS, April 2025) includes ML-KEM natively — no external deps. "
            "OQS-Provider is for testing only, not production regulated environments. "
            "FIPS 203 validation still ongoing for some implementations."
        ),
        "source": "OpenSSL 3.5 release notes; AWS s2n-tls; OQS Project",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Increased Handshake Computation",
        "problem_category": "Performance",
        "root_cause": "Software ML-KEM may be slower than hardware-accelerated classical operations.",
        "mitigation_name": "CPU instruction set acceleration (AVX2, ARM NEON, SHA extensions)",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Provides order-of-magnitude speedup for lattice arithmetic. "
            "Requires architecture-specific code paths. Not available on all embedded hardware."
        ),
        "source": "NIST FIPS 203 implementation guidance; OQS benchmarks",
    },

    # Problem 4 — Packet Loss Sensitivity
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Packet Loss Sensitivity",
        "problem_category": "Network",
        "root_cause": (
            "A larger handshake spans more TCP segments or QUIC packets. "
            "Any lost segment stalls the handshake until retransmission. "
            "Research shows ML-KEM-1024 experiences up to 75% performance degradation "
            "at 1% packet loss."
        ),
        "mitigation_name": "Session Resumption (PSK) to avoid full handshake on reconnect",
        "mitigation_status": "RFC",
        "tradeoffs": "Only helps returning connections. First connection still fully exposed.",
        "source": "RFC 8446; ScienceDirect: Comparative analysis of PQ QUIC and TLS (2025)",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Packet Loss Sensitivity",
        "problem_category": "Network",
        "root_cause": "TCP retransmission timer adds 1 RTO (typically 200–1000 ms) per lost segment.",
        "mitigation_name": "QUIC for improved loss recovery (no HoL blocking, stream multiplexing)",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "QUIC shows 2 ms/ms latency slope vs TCP-TLS 4.5 ms/ms under high latency. "
            "QUIC deployment requires UDP to be unblocked, which some firewalls prevent. "
            "QUIC handshake also carries large PQ messages."
        ),
        "source": "RFC 9000; RFC 9001; ScienceDirect QUIC vs TLS PQ comparison (2025)",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Packet Loss Sensitivity",
        "problem_category": "Network",
        "root_cause": "Large certificate bytes increase exposure to packet loss during the handshake.",
        "mitigation_name": "TLS Certificate Compression to reduce certificate flight size",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Reduces cert bytes but does not reduce key_share size. "
            "Helps most when certificate chain is the dominant cost."
        ),
        "source": "RFC 8879",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Packet Loss Sensitivity",
        "problem_category": "Network",
        "root_cause": "Default TCP initial congestion window may be insufficient for large PQ handshakes.",
        "mitigation_name": "Tuned TCP Initial Congestion Window (IW10, RFC 6928)",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Allows server to send more data before waiting for ACK. "
            "Can increase congestion on already-loaded links. "
            "Requires server-side kernel tuning."
        ),
        "source": "RFC 6928",
    },

    # Problem 5 — QUIC Anti-Amplification (Hybrid)
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "QUIC Anti-Amplification Pressure",
        "problem_category": "Network / QUIC",
        "root_cause": (
            "A hybrid ClientHello (~1.3 KB) allows the server to send only ~3.9 KB "
            "before address validation. The full server flight (certificate + hybrid "
            "ciphertext + CertificateVerify) can exceed this budget."
        ),
        "mitigation_name": "Certificate Compression + Address Validation Token",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Compression shrinks the certificate but not the KEM ciphertext. "
            "Address token bypasses anti-amplification for returning clients."
        ),
        "source": "RFC 8879; RFC 9000 §8.1",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "QUIC Anti-Amplification Pressure",
        "problem_category": "Network / QUIC",
        "root_cause": "No prior address validation available for new clients.",
        "mitigation_name": "QUIC Retry Mechanism for first-connection address validation",
        "mitigation_status": "RFC",
        "tradeoffs": "Adds 1 RTT to first connection. Eliminates amplification risk.",
        "source": "RFC 9000 §8.1.2",
    },

    # Problem 6 — Security Composition Uncertainty
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Security Composition Uncertainty",
        "problem_category": "Security",
        "root_cause": (
            "Combining two independent key exchange secrets (ECDHE and ML-KEM) requires "
            "a correct combiner. An incorrect combiner could allow an attacker who breaks "
            "one component to recover the full session secret."
        ),
        "mitigation_name": "IETF Hybrid Key Exchange Construction (concatenation combiner)",
        "mitigation_status": "IETF Draft",
        "tradeoffs": (
            "The concatenation-based combiner (ss = HKDF(ecdhe_ss || mlkem_ss)) is "
            "conservative and secure if either component is secure. "
            "Slightly larger key material derivation."
        ),
        "source": "draft-ietf-tls-hybrid-design-16",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "Security Composition Uncertainty",
        "problem_category": "Security",
        "root_cause": "Ad-hoc hybrid constructions risk subtle vulnerabilities.",
        "mitigation_name": "IANA-assigned named hybrid groups (X25519MLKEM768, SecP256r1MLKEM768)",
        "mitigation_status": "IETF Draft",
        "tradeoffs": (
            "Standardized named groups prevent ad-hoc combinations. "
            "Limits flexibility — only pre-approved combinations are interoperable."
        ),
        "source": "draft-ietf-tls-ecdhe-mlkem-05",
    },

    # Problem 7 — PQ Certificate Authentication Inflation
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "PQ Certificate Authentication Inflation",
        "problem_category": "Certificate",
        "root_cause": (
            "If ML-DSA is used for authentication, certificate sizes increase dramatically: "
            "ML-DSA-65 signature ~3309 bytes vs ECDSA P-256 ~72 bytes. "
            "Total server-to-client flight with PQ certs reaches ~17 KB vs ~5 KB classical. "
            "Cloudflare found that crossing 10 KB triggered 60%+ handshake slowdown."
        ),
        "mitigation_name": "TLS Certificate Compression (brotli achieves 30–50% reduction)",
        "mitigation_status": "RFC",
        "tradeoffs": "Helps but cannot compress a 17 KB flight to fit in a 3.9 KB QUIC budget.",
        "source": "RFC 8879; Cloudflare PQ signatures analysis 2024",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "PQ Certificate Authentication Inflation",
        "problem_category": "Certificate",
        "root_cause": "PQ authentication migration lags behind PQ key exchange.",
        "mitigation_name": "Maintain classical ECDSA certificates during hybrid transition",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Avoids certificate inflation while PQ auth ecosystem matures. "
            "Does not protect against harvest-now/decrypt-later for authentication. "
            "Accepted by NIST guidance as a pragmatic transition approach."
        ),
        "source": "NIST IR 8547; Cloudflare PQ blog 2025",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "PQ Certificate Authentication Inflation",
        "problem_category": "Certificate",
        "root_cause": "X.509 infrastructure not ready to issue PQ certificates at scale.",
        "mitigation_name": "Merkle Tree Certificates (Let's Encrypt proposal)",
        "mitigation_status": "Research / Draft",
        "tradeoffs": (
            "Reduces per-connection cert bytes by sharing proof data across many certificates. "
            "Let's Encrypt targets staging by late 2026 and production by 2027. "
            "Requires changes to CA, browser, and server software."
        ),
        "source": "TechTimes / Let's Encrypt Merkle Tree Cert announcement 2026; arXiv 2604.04191",
    },

    # Problem 8 — High-RTT / Mobile Network Latency
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "High-RTT and Mobile Network Latency",
        "problem_category": "Latency",
        "root_cause": (
            "On mobile or satellite links, larger handshake bytes directly translate to "
            "more RTTs. Cloudflare data: +9 KB causes ~15% slowdown; crossing 10 KB "
            "triggers an extra RTT causing >60% handshake slowdown."
        ),
        "mitigation_name": "Session Resumption + PSK to amortize handshake cost",
        "mitigation_status": "RFC",
        "tradeoffs": "Helps repeat connections only. First connection still suffers full cost.",
        "source": "RFC 8446; Cloudflare PQ 2025 report; arXiv 2604.24869",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "High-RTT and Mobile Network Latency",
        "problem_category": "Latency",
        "root_cause": "Geographically distant servers amplify per-RTT costs of large handshakes.",
        "mitigation_name": "CDN / Edge Termination close to the client",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Reduces effective RTT by terminating TLS at a nearby PoP. "
            "Moves the trust boundary; the CDN sees plaintext. "
            "Does not help direct connections."
        ),
        "source": "Cloudflare / AWS CloudFront deployment architecture",
    },
    {
        "deployment_mode": "Hybrid TLS 1.3",
        "problem": "High-RTT and Mobile Network Latency",
        "problem_category": "Latency",
        "root_cause": "TCP-TLS is more sensitive to latency than QUIC (4.5 ms/ms vs 2 ms/ms slope).",
        "mitigation_name": "QUIC transport for lower latency slope under high RTT",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "QUIC provides better latency scaling. Requires UDP to be unblocked. "
            "QUIC's 0-RTT amplifies first-connection handshake cost if large."
        ),
        "source": "ScienceDirect: Comparative analysis PQ QUIC vs TLS (2025); RFC 9001",
    },

    # =========================================================================
    # DEPLOYMENT MODE 3: PQ-Only TLS 1.3
    # =========================================================================

    # Problem 1 — Compatibility Failure
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Compatibility Failure with Legacy Infrastructure",
        "problem_category": "Compatibility",
        "root_cause": (
            "Most deployed TLS stacks (OpenSSL < 3.5, BoringSSL without PQ patch, "
            "Windows SChannel, Java JSSE) only recognize classical named groups. "
            "PQ-only named groups from draft-ietf-tls-mlkem are not yet widely supported. "
            "CRYSTALS-Kyber (pre-NIST) will be removed from AWS endpoints in 2026."
        ),
        "mitigation_name": "Restrict PQ-only to internal / controlled environments",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Safe for lab, internal microservices, or AWS-to-AWS traffic. "
            "Not viable for public Internet without client-side ML-KEM support."
        ),
        "source": "AWS PQ-TLS blog; systemshardening.com deployment guide; s2n-tls docs",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Compatibility Failure with Legacy Infrastructure",
        "problem_category": "Compatibility",
        "root_cause": "Clients without ML-KEM support cannot complete PQ-only handshakes.",
        "mitigation_name": "OpenSSL 3.5 + draft-ietf-tls-mlkem as production-ready baseline",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "OpenSSL 3.5 (LTS, April 2025) ships ML-KEM natively. NGINX and HAProxy "
            "built against it gain PQ TLS without patches. Adoption depends on OS upgrade cycle."
        ),
        "source": "OpenSSL 3.5 release; cryptomathic.com RHEL 9.6 lab guide",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Compatibility Failure with Legacy Infrastructure",
        "problem_category": "Compatibility",
        "root_cause": "Wide client diversity means many cannot handle PQ-only during transition.",
        "mitigation_name": "Hybrid fallback server policy (advertise both classical and PQ groups)",
        "mitigation_status": "IETF Draft",
        "tradeoffs": (
            "Ensures connectivity for classical clients while offering PQ to capable ones. "
            "Effectively transitions to hybrid mode, not true PQ-only."
        ),
        "source": "draft-ietf-tls-hybrid-design-16",
    },

    # Problem 2 — No Classical Security Hedge
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "No Classical Security Hedge",
        "problem_category": "Security",
        "root_cause": (
            "PQ-only relies entirely on ML-KEM. If a flaw is discovered in ML-KEM "
            "(implementation or mathematical), no ECDHE backup protects past sessions "
            "or live connections."
        ),
        "mitigation_name": "Use hybrid mode during the transition period",
        "mitigation_status": "IETF Draft",
        "tradeoffs": (
            "Restores classical hedge at the cost of larger handshake. "
            "Recommended by NIST IR 8547 for the transition period until "
            "PQC ecosystem matures."
        ),
        "source": "NIST IR 8547; draft-ietf-tls-hybrid-design-16",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "No Classical Security Hedge",
        "problem_category": "Security",
        "root_cause": "ML-KEM implementation bugs can undermine security even if FIPS 203 is sound.",
        "mitigation_name": "NIST ACVP (Automated Cryptographic Validation Protocol) testing",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Validates implementation correctness against NIST test vectors. "
            "Does not protect against side-channel attacks or future algorithmic breaks."
        ),
        "source": "NIST FIPS 203; ACVP test suite",
    },

    # Problem 3 — KEM vs NIKE Protocol Mismatch
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "KEM vs NIKE Protocol Mismatch",
        "problem_category": "Protocol",
        "root_cause": (
            "TLS 1.3 key_share was designed for NIKE (Non-Interactive Key Exchange) like DH: "
            "both parties derive the same secret independently. ML-KEM is a KEM: the server "
            "encapsulates to the client's public key and sends a ciphertext. The current "
            "draft-ietf-tls-mlkem maps this into the key_share mechanism, which works but "
            "is not a clean fit."
        ),
        "mitigation_name": "draft-ietf-tls-mlkem KEM integration profile",
        "mitigation_status": "IETF Draft",
        "tradeoffs": (
            "Pragmatic approach using existing TLS 1.3 message structure. "
            "Supported in OpenSSL 3.5 and s2n-tls. Not as clean as a ground-up KEM protocol."
        ),
        "source": "draft-ietf-tls-mlkem-07",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "KEM vs NIKE Protocol Mismatch",
        "problem_category": "Protocol",
        "root_cause": "A purpose-built KEM-based TLS variant could be more efficient.",
        "mitigation_name": "KEMTLS — TLS using KEM-based authentication (replaces signature auth)",
        "mitigation_status": "Research Proposal",
        "tradeoffs": (
            "Eliminates PQ signature from handshake; uses KEM certificates instead. "
            "Reduces handshake size significantly. Requires new certificate infrastructure "
            "and is not yet standardized. CDN compatibility requires PDK variant."
        ),
        "source": "KEMTLS paper (Schwabe, Stebila, Wiggers 2020); arXiv 2603.11006",
    },

    # Problem 4 — PQ Certificate Bloat
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "PQ Certificate Authentication Bloat",
        "problem_category": "Certificate",
        "root_cause": (
            "ML-DSA-65: 1952-byte public key, 3309-byte signature. "
            "SLH-DSA-128s: 32-byte key but 7856-byte signature. "
            "A 2-level chain (leaf + intermediate) with ML-DSA-65 can reach 14–17 KB "
            "for the full server Certificate + CertificateVerify flight."
        ),
        "mitigation_name": "TLS Certificate Compression (RFC 8879)",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "30–50% reduction. Does not reduce below QUIC anti-amplification limit "
            "for long PQ chains. Requires both endpoints to support it."
        ),
        "source": "RFC 8879; arXiv 2604.06100 (ML-DSA/SLH-DSA in TLS 1.3)",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "PQ Certificate Authentication Bloat",
        "problem_category": "Certificate",
        "root_cause": "Repeated certificate download on every new connection adds latency.",
        "mitigation_name": "TLS Cached Information Extension (RFC 7924)",
        "mitigation_status": "RFC",
        "tradeoffs": "Only helps repeat connections. Cache invalidation on cert renewal.",
        "source": "RFC 7924",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "PQ Certificate Authentication Bloat",
        "problem_category": "Certificate",
        "root_cause": "X.509 CA ecosystem cannot yet issue PQ certificates at scale.",
        "mitigation_name": "Merkle Tree Certificates (shared proof, reduced per-connection bytes)",
        "mitigation_status": "Research / Draft",
        "tradeoffs": (
            "Architecturally elegant. Let's Encrypt targets 2026–2027. "
            "Breaks compatibility with current certificate validation logic."
        ),
        "source": "arXiv 2604.04191; TechTimes 2026",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "PQ Certificate Authentication Bloat",
        "problem_category": "Certificate",
        "root_cause": "Long-lived certificates require OCSP checks that add latency.",
        "mitigation_name": "Short-lived certificates (no OCSP needed)",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Eliminates OCSP round-trip and revocation complexity. "
            "Requires frequent automated renewal (ACME/Let's Encrypt style). "
            "Higher CA load."
        ),
        "source": "Let's Encrypt / ACME RFC 8555; Cloudflare short-lived cert proposal",
    },

    # Problem 5 — Extreme QUIC Anti-Amplification
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Extreme QUIC Anti-Amplification Pressure",
        "problem_category": "Network / QUIC",
        "root_cause": (
            "PQ-only ClientHello (~1.3 KB with ML-KEM-768 key share) allows server to send "
            "only ~3.9 KB. Full PQ server flight (PQ cert chain + KEM ciphertext + "
            "CertificateVerify) can reach 17 KB — far exceeding the 3x limit. "
            "Server must stall and wait for client ACK before completing handshake."
        ),
        "mitigation_name": "QUIC Retry + Address Validation Token for returning clients",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Retry adds 1 RTT to first connection. Token eliminates the problem "
            "for returning clients. Does not help first-time connections without padding."
        ),
        "source": "RFC 9000 §8.1; arXiv 2603.11006",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Extreme QUIC Anti-Amplification Pressure",
        "problem_category": "Network / QUIC",
        "root_cause": "The 3x anti-amplification limit is fixed by the QUIC RFC and cannot be negotiated.",
        "mitigation_name": "Client sends padded QUIC Initial to increase server budget",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Larger client Initial allows server to send more before validation. "
            "Increases client bandwidth usage. Only works if the client is aware of "
            "the server's large response."
        ),
        "source": "RFC 9000 §14.1 (min datagram size); IETF discussion threads",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Extreme QUIC Anti-Amplification Pressure",
        "problem_category": "Network / QUIC",
        "root_cause": "PQ certificate chain dominates the server response size.",
        "mitigation_name": "Certificate Compression to reduce server response below 3x limit",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "Compression alone is unlikely to bring a 17 KB PQ chain below 3.9 KB. "
            "Most effective when combined with chain minimization and short chains."
        ),
        "source": "RFC 8879",
    },

    # Problem 6 — High Packet Loss Degradation
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "High Packet Loss Degradation",
        "problem_category": "Network",
        "root_cause": (
            "Research shows ML-KEM-1024 experiences up to 75% performance degradation "
            "at 1% packet loss. ML-DSA authentication is 31.2% slower at 1% loss and "
            "43.1% slower at 2% loss. Larger PQ messages span more packets, "
            "increasing exposure to loss events."
        ),
        "mitigation_name": "QUIC transport (independent stream loss recovery, no HoL blocking)",
        "mitigation_status": "RFC",
        "tradeoffs": (
            "QUIC handles loss per stream without blocking other streams. "
            "Still suffers when Initial/Handshake packets are lost. "
            "Requires UDP reachability."
        ),
        "source": "RFC 9000; ScienceDirect PQ QUIC vs TLS (2025); MDPI Cryptography 2025",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "High Packet Loss Degradation",
        "problem_category": "Network",
        "root_cause": "Full PQ handshake on every new connection maximizes loss exposure.",
        "mitigation_name": "Session Resumption + TLS Cached Certificates for repeat connections",
        "mitigation_status": "RFC",
        "tradeoffs": "Eliminates large handshake on reconnect. First connection remains vulnerable.",
        "source": "RFC 8446; RFC 7924",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "High Packet Loss Degradation",
        "problem_category": "Network",
        "root_cause": "Distant servers force large PQ messages across lossy WAN paths.",
        "mitigation_name": "Edge / CDN termination to shorten the lossy path",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Reduces exposure to lossy WAN segments. Shifts trust to CDN operator. "
            "Back-haul from CDN edge to origin may still use classical TLS."
        ),
        "source": "Cloudflare SASE blog; AWS CloudFront PQ notes",
    },

    # Problem 7 — Satellite / High-Latency Degradation
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Satellite and High-Latency Link Degradation",
        "problem_category": "Latency",
        "root_cause": (
            "GEO satellite links have RTT of 500–700 ms. A PQ handshake that triggers "
            "an extra RTT due to fragmentation adds 300–500 ms. A retransmission adds "
            "another 500+ ms. Normal PQ-only handshake on GEO satellite can take 2–3 seconds."
        ),
        "mitigation_name": "Session Resumption to eliminate full handshake on reconnect",
        "mitigation_status": "RFC",
        "tradeoffs": "Reduces satellite handshake from 2-3 s to sub-200 ms on reconnect.",
        "source": "RFC 8446; NIST 5th PQC conference paper — impact of data-heavy PQ TLS (2024)",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Satellite and High-Latency Link Degradation",
        "problem_category": "Latency",
        "root_cause": "Satellite ground stations can serve as TLS proxies to reduce effective RTT.",
        "mitigation_name": "Satellite-local Edge Termination (TLS proxy at ground station)",
        "mitigation_status": "Research / Industry Practice",
        "tradeoffs": (
            "Dramatically reduces effective RTT seen by TLS handshake. "
            "Ground station becomes a trust boundary. "
            "Not applicable for end-to-end encrypted satellite communication."
        ),
        "source": "NIST PQC satellite paper; arXiv 2510.19982 (QORE 5G/B5G)",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Satellite and High-Latency Link Degradation",
        "problem_category": "Latency",
        "root_cause": "No standardized profile exists for PQ-TLS on constrained satellite paths.",
        "mitigation_name": "Satellite-aware PQ-TLS deployment profile (research gap)",
        "mitigation_status": "Research Proposal",
        "tradeoffs": (
            "Would define recommended group selection, compression, resumption, "
            "and MTU settings for satellite links. Does not yet exist as a standard."
        ),
        "source": "Identified as gap in literature; arXiv 2603.11006",
    },

    # Problem 8 — Operational and Ecosystem Immaturity
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Operational and Ecosystem Immaturity",
        "problem_category": "Operational",
        "root_cause": (
            "CA ecosystem cannot yet issue production PQ-only certificates. "
            "FIPS 203 validation is ongoing for many implementations. "
            "Monitoring, debugging, and compliance tooling for PQ-TLS are immature. "
            "Crystals-Kyber (pre-NIST) will be removed by AWS in 2026."
        ),
        "mitigation_name": "OpenSSL 3.5 LTS as production-ready PQ baseline",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "First upstream OpenSSL release with native ML-KEM (no external deps). "
            "FIPS 140-3 validation for the ML-KEM module still in progress. "
            "OS distribution adoption varies."
        ),
        "source": "OpenSSL 3.5 release notes (April 2025); cryptomathic.com",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Operational and Ecosystem Immaturity",
        "problem_category": "Operational",
        "root_cause": "Production deployments need validated, audited implementations.",
        "mitigation_name": "AWS s2n-tls with ML-KEM production support",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Used in production for AWS KMS, ACM, Secrets Manager. "
            "Provides reference implementation but is AWS-specific. "
            "Open source but primary maintainer is AWS."
        ),
        "source": "AWS security blog — ML-KEM PQ-TLS in AWS KMS/ACM (2024)",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Operational and Ecosystem Immaturity",
        "problem_category": "Operational",
        "root_cause": "Testing and research require a flexible PQ TLS environment.",
        "mitigation_name": "OQS-Provider + OpenSSL for testbed environments",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Excellent for research, benchmarking, and interop testing. "
            "Explicitly NOT for production use in regulated environments. "
            "Supports all NIST PQC algorithms including SLH-DSA and ML-DSA."
        ),
        "source": "Open Quantum Safe project (openquantumsafe.org)",
    },
    {
        "deployment_mode": "PQ-Only TLS 1.3",
        "problem": "Operational and Ecosystem Immaturity",
        "problem_category": "Operational",
        "root_cause": "Big-bang PQ-only rollout risks user-visible failures.",
        "mitigation_name": "Staged internal deployment before public rollout",
        "mitigation_status": "Industry Practice",
        "tradeoffs": (
            "Limits failure blast radius. Delays full PQ protection. "
            "Allows tooling and monitoring to mature before broad exposure."
        ),
        "source": "Cloudflare PQ rollout blog; AWS PQ migration guidance",
    },
]

# ─────────────────────────────────────────────────────────────────────────────
# LAB-TESTED PROBLEMS  (selected for Docker Lab experiments)
# ─────────────────────────────────────────────────────────────────────────────
# Problems with DIRECT measured data from the Docker lab (experiments actually run).
LAB_TESTED = {
    ("Classical TLS 1.3", "ClientHello Size Sensitivity"),
    ("Classical TLS 1.3", "Full-Handshake Latency"),
    ("Hybrid TLS 1.3",    "ClientHello Inflation and MTU Fragmentation"),
    ("Hybrid TLS 1.3",    "Packet Loss Sensitivity"),
    ("Hybrid TLS 1.3",    "High-RTT and Mobile Network Latency"),
    ("Hybrid TLS 1.3",    "PQ Certificate Authentication Inflation"),
    ("PQ-Only TLS 1.3",   "High Packet Loss Degradation"),
    ("PQ-Only TLS 1.3",   "Satellite and High-Latency Link Degradation"),
    ("PQ-Only TLS 1.3",   "PQ Certificate Authentication Bloat"),
}

def is_lab_tested(deployment_mode, problem):
    return (deployment_mode, problem) in LAB_TESTED

# ─────────────────────────────────────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────────────────────────────────────
RESULTS_DIR = Path(__file__).resolve().parent / "outputs"
RESULTS_DIR.mkdir(exist_ok=True)

JSON_PATH = RESULTS_DIR / "problems_matrix.json"
CSV_PATH  = RESULTS_DIR / "problems_matrix.csv"
PDF_PATH  = RESULTS_DIR / "problems_matrix.pdf"

FIELDS = [
    "deployment_mode",
    "problem",
    "problem_category",
    "root_cause",
    "mitigation_name",
    "mitigation_status",
    "tradeoffs",
    "source",
]

# ─────────────────────────────────────────────────────────────────────────────
# JSON  (nested structure: mode > problem > mitigations)
# ─────────────────────────────────────────────────────────────────────────────
def write_json():
    nested = {}
    for row in MATRIX:
        mode    = row["deployment_mode"]
        problem = row["problem"]
        nested.setdefault(mode, {})
        nested[mode].setdefault(problem, {
            "problem_category": row["problem_category"],
            "root_cause":       row["root_cause"],
            "mitigations":      [],
        })
        nested[mode][problem]["mitigations"].append({
            "mitigation_name":   row["mitigation_name"],
            "mitigation_status": row["mitigation_status"],
            "tradeoffs":         row["tradeoffs"],
            "source":            row["source"],
        })

    output = {"deployment_modes": []}
    for mode_name, problems in nested.items():
        mode_obj = {"name": mode_name, "problems": []}
        for prob_name, prob_data in problems.items():
            mode_obj["problems"].append({
                "problem":          prob_name,
                "problem_category": prob_data["problem_category"],
                "root_cause":       prob_data["root_cause"],
                "mitigations":      prob_data["mitigations"],
            })
        output["deployment_modes"].append(mode_obj)

    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"[OK] JSON  -> {JSON_PATH}")

# ─────────────────────────────────────────────────────────────────────────────
# CSV  (flat: one row per mitigation)
# ─────────────────────────────────────────────────────────────────────────────
def write_csv():
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for row in MATRIX:
            writer.writerow({k: row[k] for k in FIELDS})
    print(f"[OK] CSV   -> {CSV_PATH}")

# ─────────────────────────────────────────────────────────────────────────────
# PDF  (table, landscape A4, using reportlab)
# ─────────────────────────────────────────────────────────────────────────────
def write_pdf():
    try:
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.platypus import (
            SimpleDocTemplate, Table, TableStyle,
            Paragraph, Spacer, PageBreak,
        )
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib import colors
        from reportlab.lib.units import cm
    except ImportError:
        print("[WARN] reportlab not installed. Run:  pip install reportlab")
        print("       PDF generation skipped.")
        return

    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle(
        "cell",
        fontSize=6.5,
        leading=9,
        spaceAfter=0,
        fontName="Helvetica",
    )
    header_style = ParagraphStyle(
        "header",
        fontSize=7,
        leading=9,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )
    title_style = ParagraphStyle(
        "title",
        fontSize=14,
        leading=18,
        fontName="Helvetica-Bold",
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "subtitle",
        fontSize=8,
        leading=11,
        fontName="Helvetica",
        textColor=colors.grey,
        spaceAfter=12,
    )

    PAGE_W, PAGE_H = landscape(A4)
    MARGIN = 1.2 * cm

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=landscape(A4),
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN,  bottomMargin=MARGIN,
    )

    # Column widths (must sum to PAGE_W - 2*MARGIN)
    usable = PAGE_W - 2 * MARGIN
    col_widths = [
        usable * 0.10,  # deployment_mode
        usable * 0.13,  # problem
        usable * 0.08,  # category
        usable * 0.20,  # root_cause
        usable * 0.18,  # mitigation_name
        usable * 0.08,  # status
        usable * 0.15,  # tradeoffs
        usable * 0.08,  # source
    ]

    HEADERS = [
        "Deployment Mode", "Problem", "Category", "Root Cause",
        "Mitigation Strategy", "Status", "Trade-offs", "Source",
    ]

    def p(text, style=cell_style):
        return Paragraph(str(text).replace("\n", "<br/>"), style)

    # Color map per deployment mode
    MODE_COLORS = {
        "Classical TLS 1.3": colors.HexColor("#1a3a5c"),
        "Hybrid TLS 1.3":    colors.HexColor("#1a5c3a"),
        "PQ-Only TLS 1.3":   colors.HexColor("#5c1a3a"),
    }
    ROW_ALT = {
        "Classical TLS 1.3": colors.HexColor("#dce8f5"),
        "Hybrid TLS 1.3":    colors.HexColor("#dce8f0"),  # light teal
        "PQ-Only TLS 1.3":   colors.HexColor("#f5dce8"),
    }

    story = []

    # Title
    story.append(Paragraph("StarShield - PQ-TLS Problem / Mitigation Matrix", title_style))
    story.append(Paragraph(
        "Sources: RFCs 8446 8701 8879 7924 7685 9000 9001 6928 6961 | "
        "IETF drafts: tls-ecdhe-mlkem-05, tls-hybrid-design-16, tls-mlkem-07, uta-pqc-app-00 | "
        "NIST FIPS 203 204 IR8547 | Cloudflare / AWS / OQS / arXiv",
        subtitle_style,
    ))

    # Build grouped table rows
    table_data = [[p(h, header_style) for h in HEADERS]]
    row_colors = []   # (row_index, fill_color)
    current_row = 1

    current_mode = None
    for row in MATRIX:
        mode = row["deployment_mode"]
        if mode != current_mode:
            current_mode = mode
            # Section header row
            section_cell = p(f">>  {mode}", ParagraphStyle(
                "sec", fontSize=7, fontName="Helvetica-Bold",
                textColor=colors.white,
            ))
            table_data.append(
                [section_cell] + [p("", cell_style)] * (len(HEADERS) - 1)
            )
            row_colors.append((current_row, MODE_COLORS.get(mode, colors.grey)))
            current_row += 1

        table_data.append([
            p(row["deployment_mode"]),
            p(row["problem"]),
            p(row["problem_category"]),
            p(row["root_cause"]),
            p(row["mitigation_name"]),
            p(row["mitigation_status"]),
            p(row["tradeoffs"]),
            p(row["source"]),
        ])
        # Alternate row shading by mode
        alt = ROW_ALT.get(row["deployment_mode"], colors.whitesmoke)
        row_colors.append((current_row, alt if current_row % 2 == 0 else colors.white))
        current_row += 1

    # Build table style
    ts = TableStyle([
        # Header row
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("ALIGN",      (0, 0), (-1, -1), "LEFT"),
        ("VALIGN",     (0, 0), (-1, -1), "TOP"),
        ("GRID",       (0, 0), (-1, -1), 0.25, colors.HexColor("#cccccc")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f4f4")]),
        ("TOPPADDING",  (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 4),
    ])

    # Apply section header colors
    for ri, color in row_colors:
        ts.add("BACKGROUND", (0, ri), (-1, ri), color)
        ts.add("SPAN",       (0, ri), (-1, ri))

    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(ts)
    story.append(tbl)

    doc.build(story)
    print(f"[OK] PDF   -> {PDF_PATH}")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("Generating PQ-TLS Problem-Mitigation Matrix …")
    write_json()
    write_csv()
    write_pdf()
    print("Done.")