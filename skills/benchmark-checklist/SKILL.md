---
name: benchmark-checklist
description: "Use when you run a benchmark or are about to report a measured speedup, regression or timing: vets limiter, tuning, limits, errors, repeatability, relevance and whether the work ran. Not for finding a bottleneck (use diagnosing-bugs)."
---

# Benchmark checklist

Use before you report any performance number: a before and after, a regression claim, a library or config choice. Answer each question from a run, not from reading the code.

A ballpark the user asked for needs one run plus questions 4 and 7, and a note that it was one run. A choice between options is never a ballpark.

## Before running

- Write the decision before you run: name the result that would change it and the noise floor, and stop when run-to-run spread is larger than the effect.
- Write the claim in the words you would ship ("export is 30% faster at p50 on the 60k-row dataset"). The questions test that sentence.
- Read the measurement script: what it times, counts and ignores.
- Check machine load and core count first (`uptime` and `nproc` on Linux, `uptime` and `sysctl -n hw.ncpu` on macOS, Task Manager or `Get-CimInstance Win32_Processor` on Windows). If the machine is busy and you cannot quiet it, interleave the sides and say so.

## Questions

1. **Why not double?** Name the limiter. Profile in a run you do not report, since profilers slow the work. Use per-process CPU, a runtime profiler (`py-spy` and `node --cpu-prof` anywhere; `perf` on Linux, `sample` on macOS, `wpr` on Windows), I/O wait and syscall counts (`strace -c` on Linux, `dtruss` on macOS, Process Monitor on Windows), then map the hot spot to source. If the load generator saturates first, you measured the load generator. If a change did not move the number, the limiter explains why, so find it before calling the change useless.
2. **Was it tuned?** Run every side as production runs it: release builds, production flags, batching, pools, cache warmth, same versions and data. A limiter that is a setting (commit per row, debug build, missing index) means that side is untuned: tune it and measure again. If you cannot tune a side, do not pick a winner from that run. When the user is choosing what to adopt, narrowing the claim to the code as it ships today on defaults does not fix this, because they adopt the option, not today's settings.
3. **Did it break limits?** Do the arithmetic against disk and network bandwidth, cores, and the share of time the changed piece takes. Removing a piece that is 10% of the run makes it at most about 11% faster. A result past a limit measured something other than the work.
4. **Did it error?** Count failures and non-success responses and check outputs are correct, not just present. Rejections are fast, timeouts and retries are slow.
5. **Does it reproduce?** At least 5 runs per side, alternating A B A B. Report median and range. A gap smaller than run-to-run variation is no measurable difference. When the call is close, use a rank-sum test or the harness's own statistics.
6. **Does it matter?** Measure the end-to-end path a user waits on and report the micro result as a share of the whole.
7. **Did it happen?** Confirm the work ran inside the timed region: the request arrived, the rows were written, the result was used. Lazy generators, unawaited promises and discarded results time nothing.

## Report

Lead with the verdict: faster, slower, no measurable difference, or inconclusive. Give the number, unit, run count, range and limiter ("p50 41 ms to 33 ms, median of 7 runs per side, range 32 to 35 ms, bound by JSON parsing on one core"). Call it inconclusive when you cannot name the limiter, a side ran untuned, or you could not check questions 4 and 7, and name the gap. Keep a PR body to one primary number; put the runs, range, and limiter evidence in a linked artifact or notes file.
