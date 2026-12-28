# Benchmark follow-ups

1. **Separate PPC constness from the dispatch scheme.** Keep `case` and
   `union` as schemes, and sweep a separate open/const axis for those PPC
   implementations. Have templates read that axis rather than infer constness
   from a `-const` suffix. Leave the plain-C controls out of that sweep.
2. **Hold the shapes workload size fixed.** Generate the same number of input
   objects for every alternative count, with deterministic ordering and each
   selected kind represented. Keep the fixture and reference result shared
   across implementations. Then one timed traversal does the same number of
   dispatches at every point in the sweep.
3. **Consolidate language-specific timing code.** Review
   `benchgen/templates/timing.j2` alongside the source templates, build
   adapters, and native support files. Give each timing loop a clear home
   without hiding the warmup, accumulator, or anti-optimization barrier from
   someone reading the benchmark.
4. **Use one CMake build path for both ppchibicc backends.** Native PPC already
   uses `support/ppc/CMakeLists.txt`; the PPC LLVM adapter still compiles and
   links in Python. Use the same CMake targets for both, with separate build
   directories, explicit backend flags and LLVM tool paths, and no changes to
   the same-TU or split-TU benchmark layouts.
