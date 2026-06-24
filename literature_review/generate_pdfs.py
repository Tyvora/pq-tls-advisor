#!/usr/bin/env python3
"""
StarShield - PQ-TLS Decision Advisor
Generate 3 PDF variants of the Problem-Mitigation Matrix

  report_A.pdf  Full research report (intro + written sections + references)
  report_B.pdf  Enhanced table only (colour-coded by status)
  report_C.pdf  Short mode summary + table per mode
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from generate_matrix import MATRIX

try:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph,
        Spacer, PageBreak, HRFlowable, KeepTogether,
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.units import cm
    from reportlab.platypus.flowables import HRFlowable
except ImportError:
    print("[ERROR] reportlab not found. Run: pip install reportlab")
    sys.exit(1)

# ─────────────────────────────────────────────────────────────────────────────
# PATHS
# ─────────────────────────────────────────────────────────────────────────────
RESULTS = Path(__file__).resolve().parent / "outputs"
RESULTS.mkdir(exist_ok=True)

PATH_A = RESULTS / "report_A.pdf"
PATH_B = RESULTS / "report_B.pdf"
PATH_C = RESULTS / "report_C.pdf"

# ─────────────────────────────────────────────────────────────────────────────
# COLOUR PALETTE
# ─────────────────────────────────────────────────────────────────────────────
C_DARK    = colors.HexColor("#1a1a2e")
C_CLASSIC = colors.HexColor("#1a3a5c")
C_HYBRID  = colors.HexColor("#1a5c3a")
C_PQONLY  = colors.HexColor("#5c1a3a")

C_CLASSIC_LIGHT = colors.HexColor("#dce8f5")
C_HYBRID_LIGHT  = colors.HexColor("#dcedf0")
C_PQONLY_LIGHT  = colors.HexColor("#f5dce8")

STATUS_COLORS = {
    "RFC":                colors.HexColor("#1a7a3a"),
    "IETF Draft":         colors.HexColor("#1a3a7a"),
    "Industry Practice":  colors.HexColor("#7a5a1a"),
    "Research Proposal":  colors.HexColor("#6a1a7a"),
    "Research / Draft":   colors.HexColor("#7a1a6a"),
    "Research / Industry Practice": colors.HexColor("#5a3a7a"),
    "Industry Practice / Draft Guidance": colors.HexColor("#7a5a1a"),
}
# Plain hex strings for inline Paragraph markup (avoid hexval() issues)
STATUS_HEX = {
    "RFC":                "1a7a3a",
    "IETF Draft":         "1a3a7a",
    "Industry Practice":  "7a5a1a",
    "Research Proposal":  "6a1a7a",
    "Research / Draft":   "7a1a6a",
    "Research / Industry Practice": "5a3a7a",
    "Industry Practice / Draft Guidance": "7a5a1a",
}

def status_hex(status):
    for key, val in STATUS_HEX.items():
        if status.startswith(key):
            return val
    return "888888"

MODE_HEADER_COLOR = {
    "Classical TLS 1.3": C_CLASSIC,
    "Hybrid TLS 1.3":    C_HYBRID,
    "PQ-Only TLS 1.3":   C_PQONLY,
}
MODE_LIGHT_COLOR = {
    "Classical TLS 1.3": C_CLASSIC_LIGHT,
    "Hybrid TLS 1.3":    C_HYBRID_LIGHT,
    "PQ-Only TLS 1.3":   C_PQONLY_LIGHT,
}

# ─────────────────────────────────────────────────────────────────────────────
# NARRATIVE CONTENT  (for PDF A and PDF C)
# ─────────────────────────────────────────────────────────────────────────────
ABSTRACT = (
    "This document presents a structured literature review of deployment "
    "challenges in TLS 1.3 under three post-quantum transition scenarios: "
    "Classical TLS 1.3 (RFC 8446), Hybrid TLS 1.3 (ECDHE combined with "
    "ML-KEM, FIPS 203), and PQ-Only TLS 1.3. Across the three modes, "
    "22 distinct problems are identified spanning handshake performance, "
    "certificate infrastructure, network compatibility, middlebox behaviour, "
    "QUIC integration, and operational readiness. For each problem, all known "
    "mitigation strategies are documented with their standardisation status "
    "and trade-offs, sourced from IETF RFCs, active drafts, NIST publications, "
    "and industry reports from Cloudflare, AWS, and the Open Quantum Safe "
    "project. The resulting problem-mitigation matrix serves as the "
    "foundational knowledge base for an automated PQ-TLS deployment "
    "recommendation system (StarShield Decision Advisor)."
)

INTRO_PARAGRAPHS = [
    (
        "The security of classical public-key cryptography -- RSA, "
        "Diffie-Hellman, and ECDSA -- rests on the computational hardness of "
        "integer factorisation and the discrete logarithm problem. Shor's "
        "algorithm, running on a sufficiently large quantum computer, would "
        "solve both problems in polynomial time, rendering classical TLS key "
        "exchange and digital signatures cryptographically broken."
    ),
    (
        "The 'harvest now, decrypt later' (HNDL) threat makes the transition "
        "urgent even before such quantum computers exist. Nation-state "
        "adversaries are believed to be recording encrypted internet traffic "
        "today, intending to decrypt it once quantum hardware matures. "
        "Sensitive communications with long confidentiality requirements "
        "(government, finance, healthcare) are therefore already at risk."
    ),
    (
        "NIST addressed this threat by standardising three post-quantum "
        "cryptography (PQC) algorithms in August 2024: FIPS 203 (ML-KEM, "
        "key encapsulation), FIPS 204 (ML-DSA, digital signatures), and "
        "FIPS 205 (SLH-DSA, hash-based signatures). These algorithms are "
        "being integrated into TLS 1.3 (RFC 8446), the dominant secure "
        "transport protocol."
    ),
    (
        "However, PQC algorithms produce substantially larger keys and "
        "signatures than classical counterparts. ML-KEM-768 produces a "
        "1184-byte public key versus 32 bytes for X25519. ML-DSA-65 produces "
        "a 3309-byte signature versus 72 bytes for ECDSA P-256. These size "
        "increases create cascading engineering challenges: fragmented "
        "handshakes, middlebox incompatibility, QUIC anti-amplification "
        "violations, certificate bloat, and degraded performance on lossy or "
        "high-latency links."
    ),
    (
        "This document systematically reviews these challenges across three "
        "TLS 1.3 deployment modes and catalogues all known mitigation "
        "strategies. It does not compare the three modes against each other "
        "but treats each as an independent deployment scenario, documenting "
        "its own distinct set of problems and solutions."
    ),
]

METHODOLOGY = (
    "Sources were collected from four categories: (1) IETF standards (RFCs) "
    "and active working-group drafts; (2) NIST publications, FIPS standards, "
    "and the proceedings of the 5th PQC Standardisation Conference (2024); "
    "(3) industry technical reports from Cloudflare, AWS, Google, and the "
    "Open Quantum Safe (OQS) project; and (4) peer-reviewed academic papers "
    "from IEEE, Springer, arXiv, MDPI, and ScienceDirect (2020-2026). "
    "For each identified problem the root cause is stated, all known "
    "mitigations are listed, the standardisation status of each mitigation "
    "is classified (RFC, IETF Draft, Industry Practice, or Research "
    "Proposal), and known trade-offs are documented."
)

MODE_INTROS = {
    "Classical TLS 1.3": (
        "Classical TLS 1.3, standardised in RFC 8446 (August 2018), uses "
        "X25519 or P-256 for key exchange and RSA or ECDSA for "
        "authentication. It is universally supported across browsers, "
        "operating systems, and network equipment. Its deployment challenges "
        "are well-understood and largely mitigated by existing standards. "
        "They are documented here as a baseline, since many also affect "
        "hybrid and PQ-only deployments."
    ),
    "Hybrid TLS 1.3": (
        "Hybrid TLS 1.3 combines classical ECDHE with ML-KEM in a single "
        "key_share extension, using a concatenation-based combiner "
        "(draft-ietf-tls-hybrid-design). The most widely deployed variant "
        "is X25519MLKEM768 (draft-ietf-tls-ecdhe-mlkem). By mid-2025, "
        "Cloudflare reported that over two-thirds of human-generated TLS "
        "traffic to its network used hybrid ML-KEM. Hybrid mode provides "
        "a quantum-resistant hedge while retaining classical security, "
        "at the cost of a larger ClientHello and increased handshake size."
    ),
    "PQ-Only TLS 1.3": (
        "PQ-Only TLS 1.3 uses ML-KEM exclusively for key exchange, without "
        "any classical ECDHE component. It represents the long-term target "
        "architecture but is currently limited to controlled or internal "
        "deployments. OpenSSL 3.5 (LTS, April 2025) is the first upstream "
        "release with native ML-KEM support. AWS uses PQ-only ML-KEM in "
        "production for KMS, ACM, and Secrets Manager. Wider public Internet "
        "deployment awaits broader client-side support and CA ecosystem "
        "maturity."
    ),
}

# Comparison text for each (deployment_mode, problem) pair
COMPARISONS = {
    ("Classical TLS 1.3", "Middlebox Incompatibility"): (
        "GREASE is a preventive ecosystem measure that should be sent by "
        "all clients regardless of known compatibility problems. "
        "Compatibility mode is a corrective disguise that addresses the "
        "root cause of why middleboxes fail. Staged rollout is an "
        "operational safety net. All three are typically deployed together: "
        "GREASE during protocol design, compatibility mode in every "
        "ClientHello, and staged rollout during the transition period."
    ),
    ("Classical TLS 1.3", "Large Certificate Chains"): (
        "Compression helps all connections but requires both endpoints to "
        "support the extension. Caching only helps repeat connections but "
        "requires no server-side change. OCSP stapling reduces "
        "revocation-check round-trips for all clients. Chain minimisation "
        "is free but fragile if clients cannot build the chain from their "
        "trust store. Best practice combines compression + stapling + "
        "minimisation for maximum reduction."
    ),
    ("Classical TLS 1.3", "ClientHello Size Sensitivity"): (
        "Padding is a workaround for broken implementations. It should be "
        "used only when specific size-dependent failures are observed. "
        "It increases first-flight bytes for all connections and should "
        "be disabled once the problematic equipment is updated."
    ),
    ("Classical TLS 1.3", "Full-Handshake Latency"): (
        "Session resumption is safe and widely supported; it should be the "
        "default optimisation for returning connections. 0-RTT offers "
        "maximum latency reduction but introduces replay risk and must be "
        "restricted to idempotent operations. The two mitigations are "
        "complementary: resumption for authenticated sessions, 0-RTT "
        "only where replay is provably safe."
    ),
    ("Classical TLS 1.3", "0-RTT Replay Attack Risk"): (
        "Server-side anti-replay provides a protocol-level guarantee but "
        "requires distributed state for multi-server deployments. "
        "Application-layer idempotency is simpler to reason about and does "
        "not require cross-server coordination. Both should be used together: "
        "server anti-replay as a defence-in-depth layer and application "
        "idempotency as the primary design constraint."
    ),
    ("Classical TLS 1.3", "QUIC Anti-Amplification Pressure"): (
        "Compression and address validation tokens complement each other: "
        "compression reduces the size of the response that must fit within "
        "the 3x limit; tokens eliminate the limit for returning clients. "
        "The Retry mechanism resolves the problem for new clients at the "
        "cost of one additional RTT. For latency-sensitive applications, "
        "tokens are preferred; for security-sensitive first connections, "
        "Retry is more appropriate."
    ),
    ("Hybrid TLS 1.3", "ClientHello Inflation and MTU Fragmentation"): (
        "The most effective mitigation is sending a single, pre-agreed "
        "hybrid named group (X25519MLKEM768), which keeps the key_share "
        "to one entry. Avoiding speculative key shares minimises size "
        "but increases HRR risk if group preferences diverge. MTU-aware "
        "configuration is a transport-layer complement, not a substitute. "
        "QUIC multi-packet Initial is the most transparent solution but "
        "only applicable to QUIC-based connections."
    ),
    ("Hybrid TLS 1.3", "Middlebox Rejection of Large Key Shares"): (
        "GREASE is preventive. Staged rollout is operational. Controlled "
        "fallback policy is a last resort with security implications -- "
        "silent downgrade to classical removes PQ protection entirely. "
        "The Cloudflare experience (deploying X25519+Kyber in 2023) showed "
        "that a small but non-zero fraction of connections failed due to "
        "middlebox issues, making staged rollout essential."
    ),
    ("Hybrid TLS 1.3", "Increased Handshake Computation"): (
        "Optimised software libraries (OpenSSL 3.5, s2n-tls) should be "
        "the first choice, as they require no hardware changes. Hardware "
        "acceleration provides an order-of-magnitude speedup on servers "
        "processing thousands of connections per second. Both mitigations "
        "are compatible and complementary."
    ),
    ("Hybrid TLS 1.3", "Packet Loss Sensitivity"): (
        "Session resumption is the highest-impact mitigation for returning "
        "clients but does not help first connections. QUIC's loss recovery "
        "is structurally better for large handshakes. Tuned IW10 helps "
        "TCP-based deployments. Certificate compression reduces the bytes "
        "at risk of loss. The recommended combination: QUIC where possible, "
        "IW10 for TCP, resumption for all returning connections, "
        "compression always."
    ),
    ("Hybrid TLS 1.3", "QUIC Anti-Amplification Pressure"): (
        "Same trade-off as in Classical mode, but the problem is more "
        "acute because the hybrid key_share increases both the ClientHello "
        "and the server ciphertext. Compression addresses the certificate "
        "portion; Retry addresses the problem structurally for new clients."
    ),
    ("Hybrid TLS 1.3", "Security Composition Uncertainty"): (
        "Both mitigations are complementary: the IETF hybrid construction "
        "defines how to combine the two secrets safely, and the named group "
        "approach ensures both parties use the same combination. Custom "
        "combiners should never be used; only the IETF-specified "
        "construction should be implemented."
    ),
    ("Hybrid TLS 1.3", "PQ Certificate Authentication Inflation"): (
        "Maintaining classical ECDSA certificates during the transition is "
        "the pragmatic near-term choice recommended by NIST IR 8547. "
        "Certificate compression provides incremental improvement. "
        "Merkle Tree Certificates are the long-term architectural solution "
        "but are 1-2 years from production deployment. Chain minimisation "
        "should always be applied regardless of the certificate type."
    ),
    ("Hybrid TLS 1.3", "High-RTT and Mobile Network Latency"): (
        "Session resumption is the highest-impact mitigation for mobile "
        "networks where users reconnect frequently. CDN termination reduces "
        "effective RTT but changes the trust boundary. QUIC provides "
        "structural improvement across all high-latency scenarios. "
        "The three mitigations are additive and should be combined."
    ),
    ("PQ-Only TLS 1.3", "Compatibility Failure with Legacy Infrastructure"): (
        "Controlled deployment is the only safe near-term option for "
        "PQ-only on the public Internet. OpenSSL 3.5 removes the main "
        "implementation barrier for servers. Hybrid fallback is a pragmatic "
        "compatibility bridge but technically moves the deployment back to "
        "Hybrid mode. PQ-only on the public Internet requires client-side "
        "support to reach critical mass first."
    ),
    ("PQ-Only TLS 1.3", "No Classical Security Hedge"): (
        "Using hybrid mode during the transition period is the "
        "NIST-recommended approach (NIST IR 8547). ACVP testing validates "
        "implementation correctness but cannot protect against future "
        "algorithmic breaks. The two mitigations address different risk "
        "layers: hybrid mode addresses cryptographic risk; ACVP addresses "
        "implementation risk."
    ),
    ("PQ-Only TLS 1.3", "KEM vs NIKE Protocol Mismatch"): (
        "The draft-ietf-tls-mlkem approach is pragmatic and deployable "
        "now with OpenSSL 3.5 and s2n-tls. KEMTLS is architecturally "
        "cleaner but requires KEM-based certificates and a CA ecosystem "
        "change that is years away. For production deployments, "
        "draft-ietf-tls-mlkem is the correct choice; KEMTLS is a research "
        "target for the next generation of the protocol."
    ),
    ("PQ-Only TLS 1.3", "PQ Certificate Authentication Bloat"): (
        "Certificate compression and cached information are both RFC-level "
        "mitigations that should always be enabled. Short-lived certificates "
        "eliminate revocation complexity. Merkle Tree Certificates are the "
        "long-term solution but require ecosystem changes. The recommended "
        "near-term combination: compression + caching + short-lived certs, "
        "with Merkle Tree Certificates planned for 2027+."
    ),
    ("PQ-Only TLS 1.3", "Extreme QUIC Anti-Amplification Pressure"): (
        "No single mitigation resolves the problem completely. QUIC Retry "
        "adds RTT. Client padding helps returning clients. Certificate "
        "compression reduces cert size but not enough to fit a full PQ "
        "chain in 3.9 KB. The correct approach is: Retry for new clients "
        "+ address validation tokens for returning clients + compression "
        "always + chain minimisation."
    ),
    ("PQ-Only TLS 1.3", "High Packet Loss Degradation"): (
        "QUIC provides the best structural improvement by recovering "
        "individual lost packets without blocking other streams. Session "
        "resumption and cached certificates together dramatically reduce "
        "exposure for returning clients. Edge termination shortens the "
        "lossy path. All four mitigations are complementary."
    ),
    ("PQ-Only TLS 1.3", "Satellite and High-Latency Link Degradation"): (
        "Session resumption is the highest-impact mitigation for satellite "
        "users who reconnect after brief outages. Ground-station TLS proxy "
        "reduces effective RTT dramatically but introduces a trust boundary. "
        "A standardised satellite-aware profile (a research gap) would "
        "provide deployment guidance combining resumption, compression, "
        "and MTU settings for constrained satellite paths."
    ),
    ("PQ-Only TLS 1.3", "Operational and Ecosystem Immaturity"): (
        "OpenSSL 3.5 and s2n-tls are the two production-grade "
        "implementations. OQS-Provider is essential for research and "
        "benchmarking but must not be used in production. Staged internal "
        "deployment is the standard risk management approach used by "
        "Cloudflare and AWS. All four mitigations reflect the current "
        "ecosystem state and will become less necessary as PQC matures."
    ),
}

# Unique references
REFERENCES = [
    ("RFC 8446", "Rescorla, E. (2018). The Transport Layer Security (TLS) Protocol Version 1.3."),
    ("RFC 8701", "Benjamin, D. (2020). Applying GREASE to TLS Extensibility."),
    ("RFC 8879", "Ghedini, A. & Vasiliev, V. (2021). TLS Certificate Compression."),
    ("RFC 7924", "Santesson, S. & Tschofenig, H. (2016). TLS Cached Information Extension."),
    ("RFC 7685", "Langley, A. (2015). TLS ClientHello Padding Extension."),
    ("RFC 9000", "Iyengar, J. & Thomson, M. (2021). QUIC: A UDP-Based Multiplexed and Secure Transport."),
    ("RFC 9001", "Thomson, M. & Turner, S. (2021). Using TLS to Secure QUIC."),
    ("RFC 6928", "Chu, J. et al. (2013). Increasing TCP's Initial Window."),
    ("RFC 6961", "Pettersen, Y. (2013). TLS Multiple Certificate Status Extension."),
    ("RFC 8555", "Barnes, R. et al. (2019). Automatic Certificate Management Environment (ACME)."),
    ("FIPS 203", "NIST. (2024). Module-Lattice-Based Key-Encapsulation Mechanism Standard (ML-KEM)."),
    ("FIPS 204", "NIST. (2024). Module-Lattice-Based Digital Signature Standard (ML-DSA)."),
    ("NIST IR 8547", "NIST. (2024). Transition to Post-Quantum Cryptography Standards."),
    ("draft-ietf-tls-ecdhe-mlkem-05", "Kwiatkowski, K. & Langley, A. (2024). Post-quantum hybrid ECDHE-MLKEM Key Agreement for TLSv1.3."),
    ("draft-ietf-tls-hybrid-design-16", "Stebila, D. et al. (2024). Hybrid Key Exchange in TLS 1.3."),
    ("draft-ietf-tls-mlkem-07", "Kwiatkowski, K. & Kampanakis, P. (2024). ML-KEM Post-Quantum Key Agreement for TLS 1.3."),
    ("draft-ietf-uta-pqc-app-00", "Reddy, T. et al. (2024). Post-Quantum Cryptography Recommendations for TLS-based Applications."),
    ("Cloudflare 2025", "Cloudflare. (2025). State of the post-quantum Internet. blog.cloudflare.com."),
    ("AWS PQ-TLS", "Amazon Web Services. (2024). ML-KEM post-quantum TLS now supported in AWS KMS, ACM, and Secrets Manager."),
    ("OQS Project", "Open Quantum Safe. (2025). liboqs and OQS-Provider. openquantumsafe.org."),
    ("arXiv 2603.11006", "Layered Performance Analysis of TLS 1.3 Handshakes: Classical, Hybrid, and Pure Post-Quantum Key Exchange. (2026)."),
    ("arXiv 2604.24869", "Network Impact of Post-Quantum Certificate Chain Sizes on Time to First Byte in TLS Deployments. (2026)."),
    ("arXiv 2604.06100", "Signature Placement in PQ TLS Certificate Hierarchies: An Experimental Study of ML-DSA and SLH-DSA in TLS 1.3. (2026)."),
    ("arXiv 2604.04191", "Merkle Tree Certificate Post-Quantum PKI for Kubernetes and Cloud-Native 5G/B5G Core. (2026)."),
    ("KEMTLS", "Schwabe, P., Stebila, D. & Wiggers, T. (2020). Post-Quantum TLS Without Handshake Signatures. ACM CCS 2020."),
    ("ScienceDirect PQ-QUIC", "Comparative analysis of post-quantum handshake performance in QUIC and TLS protocols. ScienceDirect (2025)."),
    ("MDPI Cryptography 2025", "Post-Quantum Key Exchange in TLS 1.3: Further Analysis on Performance of New Cryptographic Standards. MDPI (2025)."),
    ("NIST 5th PQC", "NIST. (2024). The impact of data-heavy, post-quantum TLS 1.3 on Time to First Byte. 5th PQC Standardisation Conference."),
]

# ─────────────────────────────────────────────────────────────────────────────
# SHARED HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def build_styles():
    base = getSampleStyleSheet()
    def add(name, **kw):
        if name not in base:
            base.add(ParagraphStyle(name, **kw))
        return base[name]

    add("DocTitle",     fontSize=20, leading=26, fontName="Helvetica-Bold",  spaceAfter=6)
    add("DocSubtitle",  fontSize=11, leading=15, fontName="Helvetica",       spaceAfter=4,  textColor=colors.HexColor("#555555"))
    add("DocMeta",      fontSize=8,  leading=11, fontName="Helvetica",       spaceAfter=14, textColor=colors.HexColor("#888888"))
    add("Abstract",     fontSize=9,  leading=13, fontName="Helvetica-Oblique", spaceAfter=6, leftIndent=30, rightIndent=30)
    add("SectionNum",   fontSize=13, leading=17, fontName="Helvetica-Bold",  spaceAfter=4,  spaceBefore=14)
    add("SubSection",   fontSize=11, leading=14, fontName="Helvetica-Bold",  spaceAfter=3,  spaceBefore=10)
    add("SubSubSection",fontSize=9.5,leading=13, fontName="Helvetica-Bold",  spaceAfter=2,  spaceBefore=6)
    add("Body",         fontSize=9,  leading=13, fontName="Helvetica",       spaceAfter=5)
    add("Bullet",       fontSize=9,  leading=13, fontName="Helvetica",       spaceAfter=3,  leftIndent=18, firstLineIndent=-12)
    add("RefEntry",     fontSize=8,  leading=11, fontName="Helvetica",       spaceAfter=3,  leftIndent=24, firstLineIndent=-24)
    add("StatusBadge",  fontSize=7.5,leading=10, fontName="Helvetica-Bold",  spaceAfter=2)
    add("CellText",     fontSize=6.5,leading=9,  fontName="Helvetica",       spaceAfter=0)
    add("CellHeader",   fontSize=7,  leading=10, fontName="Helvetica-Bold",  textColor=colors.white, spaceAfter=0)
    add("Label",        fontSize=8,  leading=11, fontName="Helvetica-Bold",  spaceAfter=1)
    return base

STYLES = build_styles()

def p(text, style="Body"):
    s = STYLES[style] if isinstance(style, str) else style
    return Paragraph(str(text), s)

def hr(color=C_DARK, thickness=0.5, space=4):
    return HRFlowable(width="100%", thickness=thickness, color=color,
                      spaceAfter=space, spaceBefore=space)

def status_color(status):
    for key, col in STATUS_COLORS.items():
        if status.startswith(key):
            return col
    return colors.grey

def grouped_matrix():
    """Return {mode: {problem: {category, root_cause, mitigations:[...]}}}"""
    out = {}
    for row in MATRIX:
        m = row["deployment_mode"]
        prob = row["problem"]
        out.setdefault(m, {})
        out[m].setdefault(prob, {
            "problem_category": row["problem_category"],
            "root_cause":       row["root_cause"],
            "mitigations":      [],
        })
        out[m][prob]["mitigations"].append({
            "name":    row["mitigation_name"],
            "status":  row["mitigation_status"],
            "trades":  row["tradeoffs"],
            "source":  row["source"],
        })
    return out

# ─────────────────────────────────────────────────────────────────────────────
# PDF A  —  Full Research Report
# ─────────────────────────────────────────────────────────────────────────────
def build_pdf_a():
    doc = SimpleDocTemplate(
        str(PATH_A), pagesize=A4,
        leftMargin=2.2*cm, rightMargin=2.2*cm,
        topMargin=2*cm, bottomMargin=2*cm,
        title="StarShield PQ-TLS Structured Literature Review",
        author="StarShield Research Team",
    )

    story = []
    data = grouped_matrix()

    # ── Title Page ───────────────────────────────────────────────────────────
    story += [
        Spacer(1, 1.5*cm),
        p("StarShield: PQ-TLS Decision Advisor", "DocTitle"),
        p("Structured Literature Review — Problem / Mitigation Matrix", "DocSubtitle"),
        hr(C_DARK, 1.5, 8),
        p("TechTalent Student Research Competition | Version 1.0 | June 2026", "DocMeta"),
        Spacer(1, 0.4*cm),
    ]

    # ── Abstract ─────────────────────────────────────────────────────────────
    story += [
        p("Abstract", "SectionNum"),
        hr(colors.HexColor("#cccccc"), 0.5, 4),
        p(ABSTRACT, "Abstract"),
        Spacer(1, 0.3*cm),
    ]

    # ── 1. Introduction ──────────────────────────────────────────────────────
    story += [p("1.  Introduction", "SectionNum"), hr(colors.HexColor("#cccccc"), 0.5, 4)]
    for para in INTRO_PARAGRAPHS:
        story.append(p(para, "Body"))

    # ── 2. Methodology ───────────────────────────────────────────────────────
    story += [
        Spacer(1, 0.2*cm),
        p("2.  Methodology", "SectionNum"),
        hr(colors.HexColor("#cccccc"), 0.5, 4),
        p(METHODOLOGY, "Body"),
    ]

    # ── 3 / 4 / 5  — Deployment Modes ───────────────────────────────────────
    mode_numbers = {
        "Classical TLS 1.3": "3",
        "Hybrid TLS 1.3":    "4",
        "PQ-Only TLS 1.3":   "5",
    }

    for mode_num, (mode_name, problems) in zip(
        ["3", "4", "5"], data.items()
    ):
        hdr_color = MODE_HEADER_COLOR.get(mode_name, C_DARK)
        story.append(PageBreak())

        # Mode title bar
        bar_data = [[p(f"{mode_num}.  {mode_name}", ParagraphStyle(
            f"bar_{mode_name}", fontSize=13, leading=17,
            fontName="Helvetica-Bold", textColor=colors.white))]]
        bar_tbl = Table(bar_data, colWidths=["100%"])
        bar_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,-1), hdr_color),
            ("TOPPADDING",    (0,0), (-1,-1), 8),
            ("BOTTOMPADDING", (0,0), (-1,-1), 8),
            ("LEFTPADDING",   (0,0), (-1,-1), 10),
        ]))
        story.append(bar_tbl)
        story.append(Spacer(1, 0.3*cm))

        # Mode overview
        story.append(p(MODE_INTROS.get(mode_name, ""), "Body"))
        story.append(Spacer(1, 0.2*cm))

        for prob_idx, (prob_name, prob_data) in enumerate(problems.items(), 1):
            cat  = prob_data["problem_category"]
            root = prob_data["root_cause"]
            mits = prob_data["mitigations"]
            comp = COMPARISONS.get((mode_name, prob_name), "")

            section_id = f"{mode_num}.{prob_idx}"

            # Problem heading
            story.append(KeepTogether([
                p(f"{section_id}  {prob_name}", "SubSection"),
                p(f"Category: {cat}", ParagraphStyle(
                    "cat", fontSize=8, leading=11, fontName="Helvetica-Oblique",
                    textColor=colors.HexColor("#555555"), spaceAfter=4)),
                hr(colors.HexColor("#dddddd"), 0.4, 3),
            ]))

            # Root cause
            story += [
                p("Root Cause", "SubSubSection"),
                p(root, "Body"),
            ]

            # Mitigation strategies
            story.append(p("Mitigation Strategies", "SubSubSection"))
            for mit_idx, mit in enumerate(mits, 1):
                sc = status_color(mit["status"])
                badge_text = (
                    f'<font color="#{status_hex(mit["status"])}"><b>[{mit["status"]}]</b></font>  '
                    f'<b>{mit["name"]}</b>'
                )
                story.append(p(badge_text, "Bullet"))
                story.append(p(f"Trade-offs: {mit['trades']}", ParagraphStyle(
                    "trade", fontSize=8.5, leading=12, fontName="Helvetica",
                    leftIndent=18, textColor=colors.HexColor("#333333"), spaceAfter=2)))
                story.append(p(f"Source: {mit['source']}", ParagraphStyle(
                    "src", fontSize=8, leading=11, fontName="Helvetica-Oblique",
                    leftIndent=18, textColor=colors.HexColor("#666666"), spaceAfter=6)))

            # Comparison
            if comp:
                story += [
                    p("Mitigation Comparison", "SubSubSection"),
                    p(comp, "Body"),
                ]

            story.append(Spacer(1, 0.25*cm))

    # ── 6. Research Gaps ─────────────────────────────────────────────────────
    story += [
        PageBreak(),
        p("6.  Research Gaps", "SectionNum"),
        hr(colors.HexColor("#cccccc"), 0.5, 4),
    ]
    gaps = [
        ("MTU-Aware PQ-TLS Deployment Profiles",
         "No standardised guidance exists for selecting hybrid group, "
         "compression settings, and number of key shares based on measured "
         "path MTU. Mobile, satellite, and IoT deployments lack "
         "environment-specific profiles."),
        ("Middlebox Compatibility Risk Scoring",
         "GREASE detects ossification but does not quantify how likely a "
         "given network path is to reject hybrid or PQ-only ClientHellos. "
         "A risk-scoring model for network paths does not yet exist."),
        ("PQ Certificate Authentication Deployment",
         "Key exchange migration (hybrid ML-KEM) is far ahead of "
         "authentication migration (ML-DSA certificates). No standardised "
         "transition timeline or deployment profile exists for PQ signatures "
         "in public CA hierarchies."),
        ("Lossy and High-RTT Network Benchmarks",
         "Published performance data is concentrated on LAN / data-centre "
         "scenarios. Real-world measurements across mobile, enterprise proxy, "
         "satellite, and rural ISP environments are sparse."),
        ("Automated Decision Support",
         "No publicly available tool maps network conditions (RTT, loss, "
         "MTU, QUIC/TCP, client population, middlebox risk) to a recommended "
         "PQ-TLS configuration. This is the gap the StarShield Decision "
         "Advisor is designed to fill."),
    ]
    for title, body in gaps:
        story += [p(f"- {title}", "SubSubSection"), p(body, "Body")]

    # ── References ───────────────────────────────────────────────────────────
    story += [
        PageBreak(),
        p("References", "SectionNum"),
        hr(colors.HexColor("#cccccc"), 0.5, 4),
    ]
    for key, citation in REFERENCES:
        story.append(p(f"<b>[{key}]</b>  {citation}", "RefEntry"))

    doc.build(story)
    print(f"[OK] PDF A -> {PATH_A}")


# ─────────────────────────────────────────────────────────────────────────────
# PDF B  —  Enhanced Table  (problem-level headers + LAB TESTED badges)
# ─────────────────────────────────────────────────────────────────────────────
def build_pdf_b():
    from generate_matrix import LAB_TESTED

    PAGE_W, PAGE_H = landscape(A4)
    MARGIN = 1.2 * cm
    doc = SimpleDocTemplate(
        str(PATH_B), pagesize=landscape(A4),
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=MARGIN,
        title="PQ-TLS Problem-Mitigation Matrix",
    )

    usable = PAGE_W - 2 * MARGIN
    # Columns: category | root_cause | mitigation | status | tradeoffs | source
    # (Problem name is now a header row — not a column)
    cw = [
        usable * 0.07,   # Category
        usable * 0.22,   # Root Cause
        usable * 0.23,   # Mitigation Strategy
        usable * 0.09,   # Status
        usable * 0.22,   # Trade-offs
        usable * 0.17,   # Source
    ]

    HEADERS = ["Category", "Root Cause", "Mitigation Strategy", "Status", "Trade-offs", "Source"]

    cs  = ParagraphStyle("cs",  fontSize=6.5, leading=9,  fontName="Helvetica")
    ch  = ParagraphStyle("ch",  fontSize=7,   leading=9,  fontName="Helvetica-Bold", textColor=colors.white)
    cmo = ParagraphStyle("cmo", fontSize=8,   leading=11, fontName="Helvetica-Bold", textColor=colors.white)
    cpr = ParagraphStyle("cpr", fontSize=7.5, leading=10, fontName="Helvetica-Bold", textColor=colors.white)

    def cp(text, style=None):
        return Paragraph(str(text), style or cs)

    # Colour for problem sub-headers (slightly lighter than mode header)
    PROB_COLORS = {
        "Classical TLS 1.3": colors.HexColor("#2a5a8c"),
        "Hybrid TLS 1.3":    colors.HexColor("#2a8c5a"),
        "PQ-Only TLS 1.3":   colors.HexColor("#8c2a5a"),
    }
    LAB_BADGE_COLOR  = colors.HexColor("#c0392b")   # red badge for lab-tested
    LIT_BADGE_COLOR  = colors.HexColor("#7f8c8d")   # grey for literature-only

    story = []
    story += [
        p("StarShield - PQ-TLS Problem / Mitigation Matrix", "DocTitle"),
        p(
            "Colour key:  "
            '<font color="#1a7a3a"><b>RFC</b></font>   '
            '<font color="#1a3a7a"><b>IETF Draft</b></font>   '
            '<font color="#7a5a1a"><b>Industry Practice</b></font>   '
            '<font color="#6a1a7a"><b>Research Proposal</b></font>'
            '          '
            '<font color="#c0392b"><b>[LAB]</b></font> = Docker Lab experiment   '
            '<font color="#7f8c8d"><b>[LIT]</b></font> = Literature only',
            ParagraphStyle("key", fontSize=8, leading=12, fontName="Helvetica", spaceAfter=8),
        ),
    ]

    rows        = [[cp(h, ch) for h in HEADERS]]
    styles_list = [
        ("BACKGROUND",    (0, 0), (-1, 0), C_DARK),
        ("ALIGN",         (0, 0), (-1, -1), "LEFT"),
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("GRID",          (0, 0), (-1, -1), 0.3, colors.HexColor("#cccccc")),
        ("TOPPADDING",    (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING",   (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 4),
    ]

    ri           = 1
    current_mode = None
    current_prob = None

    for row in MATRIX:
        mode = row["deployment_mode"]
        prob = row["problem"]
        lab  = (mode, prob) in LAB_TESTED

        # ── Mode header row ──────────────────────────────────────────────────
        if mode != current_mode:
            current_mode = mode
            current_prob = None
            hc = MODE_HEADER_COLOR.get(mode, C_DARK)
            rows.append([cp(f"   {mode}", cmo)] + [cp("", cs)] * (len(HEADERS) - 1))
            styles_list += [
                ("BACKGROUND", (0, ri), (-1, ri), hc),
                ("SPAN",       (0, ri), (-1, ri)),
                ("TOPPADDING",    (0, ri), (-1, ri), 6),
                ("BOTTOMPADDING", (0, ri), (-1, ri), 6),
            ]
            ri += 1

        # ── Problem sub-header row ───────────────────────────────────────────
        if prob != current_prob:
            current_prob = prob
            pc   = PROB_COLORS.get(mode, colors.HexColor("#444444"))
            bc   = LAB_BADGE_COLOR if lab else LIT_BADGE_COLOR
            tag  = "LAB" if lab else "LIT"
            prob_label = cp(
                f'  <b>{prob}</b>   '
                f'<font color="#{bc.hexval()[2:] if len(bc.hexval())>2 else "888888"}"></font>',
                cpr
            )
            # Build label with badge as separate cell
            badge_text = f'<font color="white"><b>[{tag}]</b></font>'
            rows.append([
                cp(badge_text, ParagraphStyle(
                    f"badge_{ri}", fontSize=7, leading=10,
                    fontName="Helvetica-Bold",
                    textColor=colors.white,
                    backColor=bc,
                )),
                cp(f"<b>{prob}</b>", ParagraphStyle(
                    f"probl_{ri}", fontSize=7.5, leading=10,
                    fontName="Helvetica-Bold", textColor=colors.white,
                )),
            ] + [cp("", cs)] * (len(HEADERS) - 2))

            styles_list += [
                ("BACKGROUND", (0, ri), (-1, ri), pc),
                ("SPAN",       (1, ri), (-1, ri)),
                ("BACKGROUND", (0, ri), (0, ri), bc),
                ("TOPPADDING",    (0, ri), (-1, ri), 5),
                ("BOTTOMPADDING", (0, ri), (-1, ri), 5),
                ("LEFTPADDING",   (0, ri), (0, ri), 6),
            ]
            ri += 1

        # ── Data row ─────────────────────────────────────────────────────────
        status_para = Paragraph(
            f'<font color="#{status_hex(row["mitigation_status"])}">'
            f'<b>{row["mitigation_status"]}</b></font>', cs
        )
        light = MODE_LIGHT_COLOR.get(mode, colors.white)
        bg    = light if ri % 2 == 0 else colors.white

        rows.append([
            cp(row["problem_category"]),
            cp(row["root_cause"]),
            cp(row["mitigation_name"]),
            status_para,
            cp(row["tradeoffs"]),
            cp(row["source"]),
        ])
        styles_list.append(("BACKGROUND", (0, ri), (-1, ri), bg))
        ri += 1

    tbl = Table(rows, colWidths=cw, repeatRows=1)
    tbl.setStyle(TableStyle(styles_list))
    story.append(tbl)

    doc.build(story)
    print(f"[OK] PDF B -> {PATH_B}")


# ─────────────────────────────────────────────────────────────────────────────
# PDF C  —  Short mode summary + per-mode table
# ─────────────────────────────────────────────────────────────────────────────
def build_pdf_c():
    doc = SimpleDocTemplate(
        str(PATH_C), pagesize=landscape(A4),
        leftMargin=1.5*cm, rightMargin=1.5*cm,
        topMargin=1.5*cm, bottomMargin=1.5*cm,
        title="StarShield PQ-TLS - Mix Report",
    )

    PAGE_W, PAGE_H = landscape(A4)
    MARGIN = 1.5 * cm
    usable = PAGE_W - 2 * MARGIN
    cw = [
        usable * 0.12,
        usable * 0.08,
        usable * 0.19,
        usable * 0.20,
        usable * 0.09,
        usable * 0.18,
        usable * 0.14,
    ]
    HEADERS = ["Problem", "Category", "Root Cause", "Mitigation Strategy", "Status", "Trade-offs", "Source"]

    cs = ParagraphStyle("c2", fontSize=6.5, leading=9, fontName="Helvetica")
    ch = ParagraphStyle("h2", fontSize=7,   leading=9, fontName="Helvetica-Bold", textColor=colors.white)
    cb = ParagraphStyle("b2", fontSize=7,   leading=9, fontName="Helvetica-Bold", textColor=colors.white)

    def cp(text, style=None):
        return Paragraph(str(text), style or cs)

    data = grouped_matrix()
    story = []

    story += [
        p("StarShield - PQ-TLS Decision Advisor", "DocTitle"),
        p("Summary Report + Mitigation Tables per Deployment Mode", "DocSubtitle"),
        hr(C_DARK, 1, 8),
        Spacer(1, 0.2*cm),
    ]

    for mode_name, problems in data.items():
        hdr_color = MODE_HEADER_COLOR.get(mode_name, C_DARK)
        light_col = MODE_LIGHT_COLOR.get(mode_name, colors.white)

        # Mode title bar
        bar_data = [[p(mode_name, ParagraphStyle(
            f"cbar_{mode_name}", fontSize=12, leading=16,
            fontName="Helvetica-Bold", textColor=colors.white))]]
        bar_tbl = Table(bar_data, colWidths=["100%"])
        bar_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,-1), hdr_color),
            ("TOPPADDING",    (0,0), (-1,-1), 7),
            ("BOTTOMPADDING", (0,0), (-1,-1), 7),
            ("LEFTPADDING",   (0,0), (-1,-1), 10),
        ]))
        story += [bar_tbl, Spacer(1, 0.2*cm)]

        # Overview paragraph
        story.append(p(MODE_INTROS.get(mode_name, ""), "Body"))
        story.append(Spacer(1, 0.15*cm))

        # Problem summary bullets
        story.append(p("Problems identified in this deployment mode:", "Label"))
        for prob_name, prob_data in problems.items():
            n_mit = len(prob_data["mitigations"])
            story.append(p(
                f"<b>{prob_name}</b> [{prob_data['problem_category']}]"
                f" -- {n_mit} mitigation{'s' if n_mit>1 else ''} identified.",
                "Bullet"
            ))
        story.append(Spacer(1, 0.2*cm))

        # Per-mode table
        rows = [[cp(h, ch) for h in HEADERS]]
        ts = [
            ("BACKGROUND", (0, 0), (-1, 0), hdr_color),
            ("ALIGN",      (0, 0), (-1, -1), "LEFT"),
            ("VALIGN",     (0, 0), (-1, -1), "TOP"),
            ("GRID",       (0, 0), (-1, -1), 0.3, colors.HexColor("#cccccc")),
            ("TOPPADDING",    (0,0), (-1,-1), 3),
            ("BOTTOMPADDING", (0,0), (-1,-1), 3),
            ("LEFTPADDING",   (0,0), (-1,-1), 4),
            ("RIGHTPADDING",  (0,0), (-1,-1), 4),
        ]

        ri = 1
        current_prob = None
        for row in MATRIX:
            if row["deployment_mode"] != mode_name:
                continue

            prob = row["problem"]
            if prob != current_prob:
                current_prob = prob
                # Problem header sub-row
                rows.append([cp(prob, cb)] + [cp("", cs)] * 6)
                ts += [
                    ("BACKGROUND", (0, ri), (-1, ri), colors.HexColor("#555555")),
                    ("SPAN",       (0, ri), (-1, ri)),
                ]
                ri += 1

            sc = status_color(row["mitigation_status"])
            status_p = Paragraph(
                f'<font color="#{status_hex(row["mitigation_status"])}"><b>{row["mitigation_status"]}</b></font>', cs
            )
            bg = light_col if ri % 2 == 0 else colors.white
            rows.append([
                cp(row["problem"]),
                cp(row["problem_category"]),
                cp(row["root_cause"]),
                cp(row["mitigation_name"]),
                status_p,
                cp(row["tradeoffs"]),
                cp(row["source"]),
            ])
            ts.append(("BACKGROUND", (0, ri), (-1, ri), bg))
            ri += 1

        tbl = Table(rows, colWidths=cw, repeatRows=1)
        tbl.setStyle(TableStyle(ts))
        story += [tbl, Spacer(1, 0.4*cm)]

        if mode_name != "PQ-Only TLS 1.3":
            story.append(PageBreak())

    doc.build(story)
    print(f"[OK] PDF C -> {PATH_C}")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("Generating 3 PDF variants ...")
    build_pdf_a()
    build_pdf_b()
    build_pdf_c()
    print("All done.")