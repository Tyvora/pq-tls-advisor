import matplotlib.pyplot as plt

STAR_NAVY = "#14345A"
GRID = "#C8C0AA"

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 12,
    "axes.titlesize": 16,
    "axes.labelsize": 13,
    "legend.fontsize": 11,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "axes.edgecolor": STAR_NAVY,
    "axes.labelcolor": STAR_NAVY,
    "xtick.color": STAR_NAVY,
    "ytick.color": STAR_NAVY,
    "text.color": STAR_NAVY,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

modes = ["Classical", "PQ-Only", "Hybrid"]
clienthello = [379, 1525, 1557]

mtu = [1500, 1280]

packet_classical = [19, 21]
packet_pq = [19, 20.667]
packet_hybrid = [19, 20.667]

maxpkt_classical = [6922, 6140]
maxpkt_pq = [6926, 6140]
maxpkt_hybrid = [6938, 6140]


def save_chart(filename):
    plt.grid(axis="y", alpha=0.35, color=GRID)
    plt.tight_layout()
    plt.savefig(filename, dpi=300, bbox_inches="tight")
    plt.show()


# 1. ClientHello size
plt.figure(figsize=(8, 5))
bars = plt.bar(modes, clienthello, color=STAR_NAVY)

plt.ylabel("ClientHello Size (bytes)")
plt.title("ClientHello Size Comparison")

for bar in bars:
    height = bar.get_height()
    plt.text(
        bar.get_x() + bar.get_width() / 2,
        height + 35,
        f"{height:.0f}",
        ha="center",
        va="bottom"
    )

save_chart("starshield_clienthello_size.png")


# 2. Packet count by MTU
plt.figure(figsize=(8, 5))

plt.plot(mtu, packet_classical, marker="o", linewidth=2, label="Classical")
plt.plot(mtu, packet_pq, marker="o", linewidth=2, linestyle="--", label="PQ-Only")
plt.plot(mtu, packet_hybrid, marker="o", linewidth=2, linestyle=":", label="Hybrid")

plt.xlabel("MTU (bytes)")
plt.ylabel("Packet Count")
plt.title("Packet Count by MTU")
plt.legend()

save_chart("starshield_packet_count_by_mtu.png")


# 3. Max packet length by MTU
plt.figure(figsize=(8, 5))

plt.plot(mtu, maxpkt_classical, marker="o", linewidth=2, label="Classical")
plt.plot(mtu, maxpkt_pq, marker="o", linewidth=2, linestyle="--", label="PQ-Only")
plt.plot(mtu, maxpkt_hybrid, marker="o", linewidth=2, linestyle=":", label="Hybrid")

plt.xlabel("MTU (bytes)")
plt.ylabel("Max Packet Length (bytes)")
plt.title("Max Packet Length by MTU")
plt.legend()

save_chart("starshield_max_packet_length_by_mtu.png")