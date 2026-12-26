# Language profiling reference

Commands and caveats below were tested on Windows on 2026-12-26 unless marked "(from docs)" or "untested".

`profiler-md <file>` produces text summaries for all four languages. Always open and check the rendered flame graph: a blank or nameless graph still exits 0.

## C++

- **Build**: from an MSVC developer shell (`vcvars64.bat`), compile with `/O2 /Zi /EHsc` and link with `/DEBUG`; a tiny hot helper can be inlined away, so mark it `__declspec(noinline)` only in a benchmark copy.
- **Record**: `samply record --save-only --presymbolicate -o prof.json.gz -- .\app.exe`
- **View**: `samply load prof.json.gz` (open the Flame Graph tab; the UI page loads from `profiler.firefox.com`). Stop the `samply load` process afterwards; its page fails in headless Chromium, so verify with headless Firefox.
- **Caveats**:
  - Admin rights: upstream asks for them, though one non-elevated run here worked.
  - Release 0.13.1 calls the flag `--unstable-presymbolicate` and writes a sidecar file (leaving raw addresses in text output without it); the newer build (tested with git `0827c70836c30697aca6adec0c038ed9e2fe78a1`) also prints 0.13.1, so check `samply record --help` for `--presymbolicate`.
  - `speedscope` cannot open `samply` files.

## Java

- **Record**: `java -XX:StartFlightRecording=filename=app.jfr,settings=profile ...` using JDK 21 (the default `java` on Windows may be JDK 8; invoke JDK 21 explicitly).
- **Flame graph**: `jfr-flame app.jfr app.html`
- **Caveats**:
  - Never pass `--cpu` to `jfr-converter` for a plain JDK recording: it drops every sample and produces a blank graph.
  - `async-profiler` has no Windows build.

## PHP

- **Record**: `php-flame script.php`
- **View**: `speedscope <file>`
- **Caveats**:
  - `php-flame` writes `.xt` files to `%TEMP%\php-flame` (or `PHP_FLAME_DIR`); `profiler-md` labels Xdebug's time units as samples.
  - Loads Xdebug for that run only; `php.ini` is untouched.
  - Command-line scripts only, not pages served by XAMPP.
  - Xdebug traces every call, so small functions called often look worse than they are; confirm with a plain timing.
  - Excimer and SPX are sampling profilers, but have no Windows build (from docs).

## Go

- **Record**: `go test -bench . -cpuprofile cpu.out`
- **View**: `go tool pprof -http=: cpu.out`, then choose `View > Flame Graph`.
- **Caveats**:
  - Block and mutex profiles are off by default (from docs).

## Drivers and hypervisors

- `samply` is the wrong tool for drivers and hypervisors.
- Windows Performance Recorder and Windows Performance Analyzer (WPR/WPA) are installed on Windows, but untested here.

## Linux (Orca VM, tested 2026-12-26)

- The VM runs under gVisor: kernel `perf` does not exist, so use each runtime's own profiler (Go pprof and execution trace).
- `~/.cache` is mounted `noexec`, so `go tool pprof` fails with permission denied; set `GOCACHE` to a writable folder under `/tmp`.
- A static PHP build (check with `ldd`) cannot load Excimer, SPX, or Xdebug.
- Playwright screenshots hang under gVisor; Chromium's own `--headless=new --screenshot` works, and without system fonts graphs draw blank bars so check that labels are visible.
- An index that wins on a small database copy still needs its build time and write lock measured at production size before shipping.
