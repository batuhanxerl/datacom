# Development notes

What we tried, why the code looks the way it does, and what is still open. The full argument with all numbers is in the [paper](../paper/main.pdf).

## How the scheduler works in code

`NrMacSchedulerOfdmaAdaptive` derives from `NrMacSchedulerOfdmaPF` and overrides four methods:

| Method | Role |
|---|---|
| `CreateUeRepresentation` | adds the urgent flag and the waiting counter to each user |
| `BeforeDlSched` | runs PF's own step, then updates the counter and the urgent flag |
| `GetUeCompareDlFn` | sorts urgent users first, then plain PF order |
| `AssignDLRBG` | tracks scheduling rounds and collects statistics, then leaves the allocation to PF |

Queue size is the RLC transmission queue of the delay-critical (5QI 82) bearer, headers included: a 100-byte packet takes about 132 B, so H = 1000 B is about 8 packets.

## Things that are easy to get wrong

- **Defaults are not the paper's settings.** `--adaptWait` defaults to 4 and `--simTime` to 2 s. The paper uses `--adaptWait=3 --simTime=4.0`; the run scripts set both.
- **Use `Seconds(ms / 1000.0)` for fractional milliseconds.** `MilliSeconds(0.25)` rounds to 0.
- **A user with an empty queue is not in the scheduler's active list**, so `BeforeDlSched` is not called for it. Any per-user state must handle the gap. Our third version did not: the waiting counter kept its old value between packets and the rule became near-strict priority. Those results were discarded.
- **Delay percentiles cover delivered packets only.** Always read them together with loss.
- **Compare schedulers within the same seed.** The spread between seeds is larger than many of the differences between schedulers.
- **Acceptance test after any change:** with `--adaptHigh=4000000000 --adaptWait=0` the per-user output must be byte-identical to PF.

## History

1. **Baseline.** RR, PF and QoS with 5G-LENA defaults (`archive/baseline_v1`). Some seeds showed 90–200 ms delay tails.
2. **RLC timer.** The tails came from the 100 ms RLC reordering timer: one packet lost in HARQ holds back the ones behind it. We set the timer to 5 ms and reran everything.
3. **Size trigger only.** Worked in scenario B. In scenario C at 3.2 Mbit/s it left the worst-user p99 at 12.1 ms, the same as PF, because a light flow never collects 1000 B.
4. **Waiting trigger.** Added to catch those flows. The first version had the counter bug above; the fixed one is the current rule and brings that point to 3.1 ms.
5. **Checks without retuning.** New seeds, Poisson arrivals, higher load and a harder channel.
6. **Choosing (H, W) from the load** (`scratch/embb-urllc-kpi/ml`). At moderate load the best grid point gained at most 1.5 % eMBB over the fixed values, so the rule kept H = 1000 B, W = 3. In overload larger values gained 13–39 %.

An early guess was that QoS loses eMBB throughput because it uses a lower MCS. The transport-block traces refuted it: the mean URLLC MCS is 25–27 for all three traced schedulers. The difference is in the number and size of the blocks, and in the HARQ retransmissions that follow.

## Choice of H and W

They are a trade-off, not an optimum. Lower values behave like QoS (less delay, less eMBB), higher ones like PF. W = 1–2 costs eMBB, and W = 8 reacts too late for light flows. The sweeps are at the end of `results/v4/summary.md`.

## Open questions and ideas

- Cap the share of resources urgent users may take, so that eMBB is not starved in overload.
- Choose H and W according to the load; this matters mainly in overload.
- Test a scheduler that puts retransmissions and new data in the same slot. This would show how much of the eMBB gain is specific to 5G-LENA.
- Test burstier URLLC traffic, moving users, several cells and mini-slots.
- Why does RR carry more eMBB than PF (about 81 against 71 Mbit/s at saturation)? Our traces do not include RR.
- Why does PF break down earlier with 20 users than with 10? Not studied.
- Reproduce the results on a second machine.
