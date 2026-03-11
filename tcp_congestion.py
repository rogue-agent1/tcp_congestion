#!/usr/bin/env python3
"""TCP congestion control — AIMD, slow start, Reno, Cubic, BBR simulation.

One file. Zero deps. Does one thing well.

Simulates TCP congestion window evolution under different algorithms.
Visualizes cwnd over time with ASCII plots.
"""
import math, sys

class TCPReno:
    """TCP Reno: slow start + AIMD congestion avoidance."""
    def __init__(self, mss=1):
        self.cwnd = 1.0       # congestion window (MSS units)
        self.ssthresh = 64.0  # slow start threshold
        self.mss = mss
        self.name = "Reno"

    def on_ack(self):
        if self.cwnd < self.ssthresh:
            self.cwnd += 1  # Slow start: exponential
        else:
            self.cwnd += 1.0 / self.cwnd  # Congestion avoidance: linear

    def on_loss(self):
        self.ssthresh = max(self.cwnd / 2, 2)
        self.cwnd = 1  # Reset to slow start (Tahoe behavior in Reno fast recovery is cwnd/2)

    def on_fast_retransmit(self):
        self.ssthresh = max(self.cwnd / 2, 2)
        self.cwnd = self.ssthresh  # Fast recovery

class TCPCubic:
    """TCP CUBIC: cubic function for window growth."""
    C = 0.4
    BETA = 0.7

    def __init__(self):
        self.cwnd = 1.0
        self.ssthresh = 64.0
        self.w_max = 64.0     # window size before last reduction
        self.t_epoch = 0      # time of last congestion event
        self.tick = 0
        self.name = "CUBIC"
        self.K = 0

    def on_ack(self):
        self.tick += 1
        if self.cwnd < self.ssthresh:
            self.cwnd += 1
            return
        t = self.tick - self.t_epoch
        # W_cubic(t) = C*(t-K)^3 + W_max
        target = self.C * (t - self.K) ** 3 + self.w_max
        if target > self.cwnd:
            self.cwnd += (target - self.cwnd) / self.cwnd
        else:
            self.cwnd += 1.0 / self.cwnd

    def on_loss(self):
        self.w_max = self.cwnd
        self.ssthresh = max(self.cwnd * self.BETA, 2)
        self.cwnd = self.ssthresh
        self.t_epoch = self.tick
        self.K = (self.w_max * (1 - self.BETA) / self.C) ** (1/3)

class TCPBBR:
    """Simplified BBR: bottleneck bandwidth and RTT based."""
    def __init__(self, btl_bw=100, min_rtt=10):
        self.cwnd = 1.0
        self.btl_bw = btl_bw      # bottleneck bandwidth estimate
        self.min_rtt = min_rtt     # minimum RTT estimate
        self.pacing_gain = 1.0
        self.cwnd_gain = 2.0
        self.phase = "startup"
        self.tick = 0
        self.name = "BBR"

    def on_ack(self):
        self.tick += 1
        if self.phase == "startup":
            self.cwnd *= 2.0 / 1.5  # ~1.33x growth
            if self.cwnd >= self.btl_bw * self.min_rtt / 1000:
                self.phase = "drain"
        elif self.phase == "drain":
            self.cwnd *= 0.9
            if self.cwnd <= self.btl_bw * self.min_rtt / 1000 * 0.8:
                self.phase = "probe_bw"
        elif self.phase == "probe_bw":
            cycle = self.tick % 8
            if cycle == 0:
                self.pacing_gain = 1.25
            elif cycle == 1:
                self.pacing_gain = 0.75
            else:
                self.pacing_gain = 1.0
            target = self.btl_bw * self.min_rtt / 1000 * self.cwnd_gain * self.pacing_gain
            self.cwnd += (target - self.cwnd) * 0.1

    def on_loss(self):
        pass  # BBR is not loss-based

def simulate(algo, rounds=200, loss_at=None):
    """Simulate and return cwnd history."""
    history = []
    for i in range(rounds):
        algo.on_ack()
        if loss_at and i in loss_at:
            if hasattr(algo, 'on_fast_retransmit'):
                algo.on_fast_retransmit()
            else:
                algo.on_loss()
        history.append(algo.cwnd)
    return history

def ascii_plot(histories, height=15, width=70):
    """Plot multiple cwnd histories."""
    all_vals = [v for h in histories.values() for v in h]
    max_val = max(all_vals) if all_vals else 1
    min_val = 0
    symbols = list("●○◆◇■")
    lines = []
    for row in range(height, -1, -1):
        threshold = min_val + (max_val - min_val) * row / height
        line = f"{threshold:6.0f} │"
        for col in range(width):
            chars = []
            for i, (name, hist) in enumerate(histories.items()):
                idx = int(col * len(hist) / width)
                if idx < len(hist) and abs(hist[idx] - threshold) <= (max_val - min_val) / height:
                    chars.append(symbols[i % len(symbols)])
            line += chars[0] if chars else " "
        lines.append(line)
    lines.append("       └" + "─" * width)
    legend = "  ".join(f"{symbols[i%len(symbols)]} {name}" for i, name in enumerate(histories))
    lines.append(f"        {legend}")
    return "\n".join(lines)

def main():
    loss_points = {80, 120, 160}
    algos = {
        "Reno": TCPReno(),
        "CUBIC": TCPCubic(),
        "BBR": TCPBBR(),
    }
    histories = {}
    for name, algo in algos.items():
        histories[name] = simulate(algo, 200, loss_points if name != "BBR" else None)

    print("TCP Congestion Control Comparison\n")
    print(ascii_plot(histories))
    print(f"\nLoss events at rounds: {sorted(loss_points)}")
    for name, hist in histories.items():
        print(f"  {name:6s}: peak={max(hist):.1f}, final={hist[-1]:.1f}, avg={sum(hist)/len(hist):.1f}")

if __name__ == "__main__":
    main()
