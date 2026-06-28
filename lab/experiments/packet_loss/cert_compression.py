"""
Experiment: PQ Certificate Bloat & Compression
Mitigation: TLS Certificate Compression (RFC 8879)

Why this is measured here (honest scoping note):
  In our handshake setup all three KEM modes (Classical/Hybrid/PQ-Only) use the
  SAME RSA certificate, because the KEM group only changes KEY EXCHANGE, not the
  certificate. Certificate *bloat* is a property of the SIGNATURE algorithm, not
  the KEM. So to measure it honestly we compare certificate types:

      RSA-2048  (classical signature)   vs   ML-DSA  (post-quantum signature)

Problem:
  PQ signature certificates are several times larger than RSA. A larger
  certificate flight means more packets, which raises loss/retransmission risk
  and handshake latency — especially on constrained MTUs.

Mitigation tested:
  RFC 8879 Certificate Compression. We measure each certificate's raw DER size
  and its DEFLATE-compressed size (gzip approximates the zlib codec named by
  RFC 8879), and estimate the packet count saved.

Finding:
  PQ certs are ~5-9.5x larger than RSA. Compression helps RSA (~5%) but is
  USELESS for PQ (~0.5%) because PQ signatures/keys are high-entropy — so
  compression does NOT solve PQ certificate bloat.

Note:
  ML-DSA is native in the OpenSSL 3.5 default provider. We probe several names
  and report whichever the build supports; unsupported ones are skipped, not faked.

Run:
  python lab/experiments/packet_loss/cert_compression.py
"""

import sys
import math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from shared.docker_helpers import (
    check_prerequisites, docker, IMAGE, CERT_VOLUME,
    init_cert_volume, generate_cert, remove_certs,
)
from shared.json_writer import save_results

EXPERIMENT = "packet_loss"
MITIGATION = "cert_compression"

# (key, label, openssl -newkey algorithm). Names verified against the OQS image:
# signature algs are MLDSA44 / MLDSA65 / MLDSA87 (FIPS 204). Unsupported ones
# are probed and skipped, not faked.
CERT_DEFS = [
    ("rsa2048", "RSA-2048 (classical)", "rsa:2048"),
    ("mldsa44", "ML-DSA-44 (PQ)",       "MLDSA44"),
    ("mldsa65", "ML-DSA-65 (PQ)",       "MLDSA65"),
    ("mldsa87", "ML-DSA-87 (PQ)",       "MLDSA87"),
]

MSS_1500 = 1460   # 1500 MTU - 40 (IP+TCP)
MSS_1280 = 1240   # 1280 MTU - 40 


def est_packets(nbytes: int, mss: int) -> int:
    #بتعطيها حجم الشهاده ومساحه البكج وبتعطيك كم بجب بتحتاج الشهاده
    return max(1, math.ceil(nbytes / mss)) if nbytes else 0


def measure_all_certs() -> dict:
    """Read DER + DEFLATE-compressed sizes for every generated cert in the volume.
    حجم الشهادة قبل الضغط كم؟
    وحجمها بعد الضغط كم؟   
    
    """
    script = (
        "for d in /certs/*/; do "
        "  name=$(basename \"$d\"); "
        "  der=$(openssl x509 -in \"$d/cert.pem\" -outform DER 2>/dev/null | wc -c); "
        "  gz=$(openssl x509 -in \"$d/cert.pem\" -outform DER 2>/dev/null | gzip -9 -c | wc -c); "
        "  echo \"$name $der $gz\"; "
        "done"
    )
    res = docker("run", "--rm", "-v", f"{CERT_VOLUME}:/certs", IMAGE, "sh", "-c", script)
    out = {}
    for line in res.stdout.splitlines():
        parts = line.split()
        if len(parts) == 3:
            name, der, gz = parts
            try:
                out[name] = {"der_bytes": int(der), "deflate_bytes": int(gz)}
            except ValueError:
                pass
    return out


def main():
    print(f"=== Experiment: {EXPERIMENT} / {MITIGATION} ===")
    check_prerequisites()
    init_cert_volume()

    available = []
    print("\n  Generating certificates (probing PQ signature support)...")
    for key, label, alg in CERT_DEFS:
        ok = generate_cert(key, alg)
        print(f"    {label:32} {'OK' if ok else 'unsupported'}")
        if ok:
            available.append((key, label))

    sizes = measure_all_certs()

    raw, summary = {}, {}
    rsa_der = sizes.get("rsa2048", {}).get("der_bytes")

    for key, label in available:
        s = sizes.get(key)
        if not s:
            continue
        der, gz = s["der_bytes"], s["deflate_bytes"]
        ratio = round((1 - gz / der) * 100, 1) if der else None
        bloat = round(der / rsa_der, 2) if rsa_der else None

        raw[key] = s
        summary[key] = {
            "label":               label,
            "raw_der_bytes":       der,
            "compressed_bytes":    gz,
            "compression_pct":     ratio,
            "bloat_vs_rsa":        bloat,
            "packets_raw_mtu1500":        est_packets(der, MSS_1500),
            "packets_compressed_mtu1500": est_packets(gz, MSS_1500),
            "packets_raw_mtu1280":        est_packets(der, MSS_1280),
            "packets_compressed_mtu1280": est_packets(gz, MSS_1280),
        }
        print(f"    {label:32} raw={der}B  deflate={gz}B  (-{ratio}%)  bloat x{bloat}")

    remove_certs()

    save_results(
        experiment = EXPERIMENT,
        mitigation = MITIGATION,
        raw_data   = raw,
        summary    = summary,
        iterations = 1,
        network    = {"compressor": "gzip/DEFLATE (approximates RFC 8879 zlib)",
                      "mss_1500": MSS_1500, "mss_1280": MSS_1280},
    )
    print("\n=== Done ===")


if __name__ == "__main__":
    main()
