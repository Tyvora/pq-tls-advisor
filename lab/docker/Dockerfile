# StarShield PQ-TLS Lab image.
# Extends the Open Quantum Safe OpenSSL 3 image with the network tooling the
# experiments need: `tc` (iproute2) for netem delay/loss + MTU, and `tcpdump`
# for packet capture. Base may be Debian (apt) or Alpine (apk); we try both.
FROM openquantumsafe/oqs-ossl3

RUN ( apt-get update && \
      apt-get install -y --no-install-recommends iproute2 tcpdump gzip && \
      rm -rf /var/lib/apt/lists/* ) \
 || ( apk add --no-cache iproute2 tcpdump gzip ) \
 || ( echo "WARNING: could not install iproute2/tcpdump" >&2 )
