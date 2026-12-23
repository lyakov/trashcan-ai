#!/usr/bin/env bash
# Memory bandwidth on the Mac Pro (Phase 11.1, docs/11-quality-next-performance-assessment.md).
#
# Question it answers: is the quality tier's writing (Qwen4 since D20) limited by memory bandwidth
# (DDR3) or by the CPU's compute? Compare what the model uses with what the
# memory can deliver:
#
#   ./scripts/membw.sh ref          the most this memory delivers (a STREAM-style
#                                   test, 12 threads, about 20 s; stop llama-server first)
#   ./scripts/membw.sh watch [N]    read the memory controller counters for N seconds
#                                   (default 60) while something else runs, e.g.
#                                   `./scripts/bench.sh write quality` in another
#                                   tmux pane. Needs sudo and the perf tool.
#
# Reading the result: if bandwidth during writing is close to the reference
# (say 70% or more), memory is the limit and smaller weights (a smaller quant)
# are the lever. If it is far below, the CPU is the limit and threads or
# batching are the levers.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$REPO_DIR/docs/benchmarks.md"
mode="${1:-}"

case "$mode" in
ref)
  if systemctl is-active --quiet llama-server 2>/dev/null; then
    echo "Stop llama-server first so the test has the memory to itself: sudo systemctl stop llama-server" >&2
    exit 1
  fi
  command -v gcc >/dev/null || { echo "Missing gcc" >&2; exit 1; }
  work="$(mktemp -d)"
  trap 'rm -rf "$work"' EXIT
  cat > "$work/stream.c" <<'C'
/* Minimal STREAM-style test: copy and triad over arrays far larger than the
   CPU caches. Bytes counted as STREAM does (copy: 2 arrays, triad: 3). */
#include <stdio.h>
#include <stdlib.h>
#include <omp.h>
#define N (64L * 1024 * 1024)   /* 64 M doubles = 512 MiB per array */
int main(void) {
    double *a = malloc(N * sizeof(double)), *b = malloc(N * sizeof(double)), *c = malloc(N * sizeof(double));
    if (!a || !b || !c) { fprintf(stderr, "out of memory\n"); return 1; }
    #pragma omp parallel for
    for (long i = 0; i < N; i++) { a[i] = 1.0; b[i] = 2.0; c[i] = 0.0; }
    double best_copy = 0, best_triad = 0;
    for (int rep = 0; rep < 10; rep++) {
        double t = omp_get_wtime();
        #pragma omp parallel for
        for (long i = 0; i < N; i++) c[i] = a[i];
        t = omp_get_wtime() - t;
        double gbs = 2.0 * N * sizeof(double) / t / 1e9;
        if (gbs > best_copy) best_copy = gbs;
        t = omp_get_wtime();
        #pragma omp parallel for
        for (long i = 0; i < N; i++) a[i] = b[i] + 3.0 * c[i];
        t = omp_get_wtime() - t;
        gbs = 3.0 * N * sizeof(double) / t / 1e9;
        if (gbs > best_triad) best_triad = gbs;
    }
    printf("%.1f %.1f %d\n", best_copy, best_triad, omp_get_max_threads());
    return a[0] == 0;   /* keep the loops from being optimized away */
}
C
  gcc -O3 -march=native -fopenmp "$work/stream.c" -o "$work/stream"
  echo "== Reference memory bandwidth (12 threads, best of 10, about 20 s)"
  read -r copy triad nthreads < <(OMP_NUM_THREADS=12 OMP_PROC_BIND=spread "$work/stream")
  echo "   copy ${copy} GB/s, triad ${triad} GB/s (${nthreads} threads)"
  { echo; echo "### Memory bandwidth reference ($(date '+%Y-%m-%d %H:%M'))"; echo
    echo "STREAM-style test, ${nthreads} threads, 4 x 16 GB DDR3-1866: copy ${copy} GB/s, triad ${triad} GB/s (theoretical peak about 59.7 GB/s)."; } >> "$OUT"
  echo "Recorded in docs/benchmarks.md"
  ;;
watch)
  secs="${2:-60}"
  command -v perf >/dev/null || { echo "Missing perf. Install it (snapshot first): omarchy snapshot create && sudo pacman -S perf" >&2; exit 1; }
  mapfile -t imcs < <(ls -d /sys/bus/event_source/devices/uncore_imc_* 2>/dev/null | xargs -rn1 basename)
  if [ ${#imcs[@]} -eq 0 ]; then
    echo "No uncore_imc counters exposed by this kernel; memory bandwidth cannot be read directly." >&2
    exit 2
  fi
  # Ivy Bridge-EP memory controller: CAS_COUNT.RD = event 0x04 umask 0x03,
  # CAS_COUNT.WR = event 0x04 umask 0x0c. Each count is one 64-byte transfer.
  ev=()
  for d in "${imcs[@]}"; do
    ev+=(-e "$d/event=0x04,umask=0x03/" -e "$d/event=0x04,umask=0x0c/")
  done
  echo "== Memory controller counters: ${#imcs[@]} counters, ${secs} s (start the workload now if it is not running)"
  sudo perf stat -a -x, -I 1000 "${ev[@]}" -- sleep "$secs" 2>&1 >/dev/null | python3 -I -c '
import re, sys, statistics
rd, wr = {}, {}
for line in sys.stdin:
    f = line.strip().split(",")
    if len(f) < 4 or not f[1].replace(".", "").isdigit():
        continue
    t, n, ev = round(float(f[0])), float(f[1]), f[3]
    # perf may print the event as umask=0x0c or umask=0xc
    d = wr if re.search(r"umask=0x0?c\b", line) else rd   # the event name itself contains a comma
    d[t] = d.get(t, 0) + n * 64 / 1e9
if not rd:
    sys.exit("No counter values read (perf may need root, or the events are not supported).")
tot = [rd.get(t, 0) + wr.get(t, 0) for t in sorted(rd)]
busy = [x for x in tot if x > 1.0] or tot
print(f"   read  median {statistics.median(rd.values()):5.1f} GB/s   max {max(rd.values()):5.1f} GB/s")
print(f"   write median {statistics.median(wr.values()) if wr else 0:5.1f} GB/s   max {max(wr.values()) if wr else 0:5.1f} GB/s")
print(f"   total median (seconds above 1 GB/s) {statistics.median(busy):5.1f} GB/s   max {max(tot):5.1f} GB/s")
'
  ;;
*)
  echo "Usage: $0 ref | watch [seconds]" >&2
  exit 1
  ;;
esac
