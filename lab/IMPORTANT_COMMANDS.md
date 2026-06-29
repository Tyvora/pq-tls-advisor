# StarShield — Important Commands (demo & verification reference)

A copy-paste reference for the judging session: prove the prototype works, run a
real experiment, and show the exact TLS / network commands used under the hood.
Run everything **from the project root** unless noted.

---

## 0. If the judge asks… run this

| The judge asks | Run |
|----------------|-----|
| "Show me it works" | `uvicorn app.main:app --reload` → open `http://127.0.0.1:8000/` |
| "Are the results validated?" | `python database_build/build_kb.py --mode strict` |
| "Run your tests" | `python database_tests/test_kb_build.py` and `python engine_tests/test_decision.py` |
| "Run a real experiment" | `python lab/experiments/clienthello_and_mtu/single_hybrid_group.py` |
| "What TLS commands did you use?" | see **§4** (openssl s_server / s_client) |
| "How did you inject faults?" | see **§5** (tc netem / MTU / tcpdump) |
| "Show the measured data" | `cat lab/results/summary/clienthello_and_mtu/single_hybrid_group.json` |

---

## 1. Prove the prototype works (fastest, no Docker)

```bash
pip install -r requirements.txt

python database_build/build_kb.py --mode strict     # validate + build the knowledge base
python database_tests/test_kb_build.py              # knowledge-base tests  (expect 5/5)
python engine_tests/test_decision.py                # decision tests        (expect 9/9)

uvicorn app.main:app --reload                       # run the advisor, then open the URL below
#   http://127.0.0.1:8000/   → click a preset (Data center / Satellite / Legacy middlebox)
```

Text-mode decision demo (no server needed):

```bash
python database_build/example_recommendation.py
```

## 2. Knowledge base (build & validate)

```bash
python database_build/build_kb.py --mode partial    # builds even if a batch is incomplete
python database_build/build_kb.py --mode strict     # full completeness + honesty checks
#   strict PASS = 38 tables, 483 rows : 14 problems · 35 mitigations · 6 configurations
```

## 3. Lab experiments (the real measurements — needs Docker)

```bash
docker pull openquantumsafe/oqs-ossl3               # base OQS OpenSSL image (once)
docker build -t pq-lab:latest lab/docker            # derived image (+ iproute2, tcpdump)

python lab/experiments/clienthello_and_mtu/single_hybrid_group.py   # ClientHello size + MTU
python lab/experiments/packet_loss/cert_compression.py              # RSA vs ML-DSA cert size
python lab/experiments/packet_loss/session_resumption.py            # loss sensitivity
python lab/experiments/handshake_latency/session_resumption.py      # RTT / latency
python lab/experiments/combined_worst_case/realistic_deployment.py  # KEM + cert under loss
#   each run writes results/raw/<problem>/<file>.json + results/summary/<problem>/<file>.json
```

## 4. The actual TLS commands (what runs inside the containers)

**Key-exchange groups:** `x25519` (classical) · `X25519MLKEM768` (hybrid) · `MLKEM768` (PQ-only)

```bash
# Server (post-quantum hybrid group, RSA certificate)
openssl s_server -cert /certs/rsa/cert.pem -key /certs/rsa/key.pem \
        -groups X25519MLKEM768 -port 4433 -www

# Client — perform the handshake
openssl s_client -connect server:4433 -groups X25519MLKEM768 -ign_eof

# Client — inspect handshake messages (see the ClientHello and its size)
openssl s_client -connect server:4433 -groups X25519MLKEM768 -msg

# Generate certificates (classical vs post-quantum signature)
openssl req -x509 -new -newkey rsa:2048 -keyout key.pem -out cert.pem -days 365 -nodes -subj /CN=pq-lab-rsa
openssl req -x509 -new -newkey mldsa65  -keyout key.pem -out cert.pem -days 365 -nodes -subj /CN=pq-lab-mldsa

# Throughput / many handshakes
openssl s_time -connect server:4433 -new
```

## 5. Network fault injection & capture (inside a container, needs NET_ADMIN)

```bash
# Inject RTT and/or packet loss (tc netem)
tc qdisc add dev eth0 root netem delay 100ms loss 5%
tc qdisc del dev eth0 root                          # clear shaping

# Constrain the path MTU (forces ClientHello fragmentation)
ip link set dev eth0 mtu 1280

# Capture packets, then count them
tcpdump -i eth0 -nn -U -w /tmp/cap.pcap
tcpdump -r /tmp/cap.pcap -nn | wc -l
```

## 6. Docker management

```bash
docker ps -a                 # running + stopped containers
docker images                # images (look for pq-lab:latest)
docker network ls            # lab network
docker logs   <name>         # server/client output
docker exec -it <name> sh    # shell into a container
docker rm -f  <name>         # remove a container
docker image inspect pq-lab:latest
```

## 7. Inspect measured results

```bash
cat lab/results/summary/clienthello_and_mtu/single_hybrid_group.json   # ClientHello 379B → ~1525-1557B
cat lab/results/summary/packet_loss/cert_compression.json              # RSA 791B → ML-DSA 5520/7478B
cat lab/results/summary/handshake_latency/session_resumption.json      # RTT-dominated latency
cat lab/results/summary/packet_loss/session_resumption.json            # ~2.5x time @ 5% loss
```

---

> **Tip for the demo:** the fastest, lowest-risk proof is **§1** (build + tests + the
> web app). The Docker lab in **§3** is the "real measurements" story — run it once
> beforehand so the result JSON files already exist if the network is slow on the day.
