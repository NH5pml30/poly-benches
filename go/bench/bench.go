package bench

import (
	"fmt"
	"os"
	"strconv"
)

var sink any

func Keep(v any) {
	sink = v
}

func Iters() int {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "usage: benchmark <iterations>")
		os.Exit(2)
	}
	n, err := strconv.Atoi(os.Args[1])
	if err != nil || n < 1 {
		fmt.Fprintln(os.Stderr, "invalid iteration count")
		os.Exit(2)
	}
	return n
}

func Report(ns, iters, sum int64) {
	fmt.Fprintf(os.Stderr, "BENCH_NS %d %d %d\n", ns, iters, sum)
}
