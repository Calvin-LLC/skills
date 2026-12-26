---
name: profiling
description: "Manual only. Record CPU profiles for C++, Java, PHP, or Go, produce a verified flame graph the user can open, and give report-only data structure advice."
disable-model-invocation: true
---

# Profiling

Record a profile, deliver a flame graph the user can open, and advise on data structures. Scope: C++, Java, PHP, and Go only. Default mode is report only, with no code edits unless the user asks for changes.

Read `references/languages.md` before capturing for the exact build flags, capture commands, flame graph viewers, and Windows caveats for C++, Java, PHP, Go, and kernel/driver targets.

## Workflow

1. **Select the profiler.** Read `references/languages.md` for the target language. For drivers and hypervisors, do not use `samply`; Windows Performance Recorder/Analyzer (WPR/WPA) is installed on Windows, though untested here.
2. **Capture on representative inputs.** Record on more than one input so advice is not fit to a single size or distribution.
3. **Inspect text and render the flame graph.** Run `profiler-md <file>` to get text output for all four languages. Render the flame graph using the language's viewer from `references/languages.md`.
4. **Verify the rendered graph.** Open and check the flame graph before handing it to the user. A blank or nameless graph still exits 0. Confirm frames are symbolized and non-empty.
5. **Advise on data structures.** Stop after the report unless the user asked for edits.

## Data structure advice

- Inspect element types, element counts, read/write ratio, and threading before recommending a change.
- Cap every claimed speedup at `1 / (1 - share)` using the total (inclusive) share, not self share (Amdahl's law).
- For a repeated linear search, swap to a hash map or set for exact lookups, or a sorted array with binary search when data is already sorted or needs order; count the build cost.
- Mark anything outside the hot path "cold, no change".
- Prefer the standard library first, then a maintained library.
- Test any comparison on more than one input.
- For C++ container selection, follow [cpp-data-structure-selection](https://github.com/sjinks/ai-skills/blob/master/skills/cpp-data-structure-selection/SKILL.md).
- For Go performance and containers, consult [cc-skills-golang](https://github.com/samber/cc-skills-golang) (note: its map-internals page still describes pre-1.24 Go maps).

### Seqlocks

Recommend a seqlock only when all five hold: small plain data, read often, written rarely, readers can retry, and no pointers that may be freed while read.

- **C++**: a plain copy racing with a writer is undefined behaviour even with fences; load and store each field as a relaxed atomic with the right fences, or publish an immutable snapshot.
- **Java**: copy fields to locals, call `validate(stamp)`, and only then use them; if it fails, retry or take `readLock()`.
- **Go**: ordinary payload reads are a data race; publish an immutable snapshot with `atomic.Pointer` and never mutate it after `Store`.
- **PHP**: not applicable inside a request.

## Measure and fix loop

When the user asks to implement optimizations rather than stop at a report:

- Follow the measure/fix loop in [profile-optimize](https://github.com/TomerAberbach/profiler-md/blob/main/skills/profile-optimize/SKILL.md) (MIT).
- Vet every benchmark number with `read skill://benchmark-checklist/SKILL.md`.
- For sustained multi-iteration tuning, run `read skill://poteto-mode/playbooks/hillclimb.md`.

## Output

Deliver: the flame graph path or viewer command (verified non-blank and symbolized), the top hot functions with shares from `profiler-md`, and data structure recommendations (with ceiling `1 / (1 - share)` for hot items and "cold, no change" for cold code).
