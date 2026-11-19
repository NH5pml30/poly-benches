package main

import (
	"bufio"
	"fmt"
	"os"
	"strconv"
	"strings"
	"time"

	"polybench/bench"
)

type shapeKind uint8

const (
	rectKind shapeKind = iota
	circleKind
	triKind
	squareKind
)

type Shape struct {
	kind shapeKind
	w, h int
	r    int
	a, b int
	s    int
}

func (s Shape) Name() string {
	switch s.kind {
	case rectKind:
		return "rect"
	case circleKind:
		return "circle"
	case triKind:
		return "tri"
	case squareKind:
		return "square"
	}
	return "shape"
}

func (s Shape) Area() int {
	switch s.kind {
	case rectKind:
		return s.w * s.h
	case circleKind:
		return 3 * s.r * s.r
	case triKind:
		return s.a * s.b / 2
	case squareKind:
		return s.s * s.s
	}
	return 0
}

func totalArea(shapes []Shape) int64 {
	var total int64
	for _, shape := range shapes {
		total += int64(shape.Area())
	}
	return total
}

func formatResult(shapes []Shape) {
	total := 0
	for _, shape := range shapes {
		area := shape.Area()
		total += area
		fmt.Printf("%s %d\n", shape.Name(), area)
	}
	fmt.Printf("total %d\n", total)
}

func main() {
	iters := bench.Iters()

	var shapes []Shape
	scanner := bufio.NewScanner(os.Stdin)
	for scanner.Scan() {
		fields := strings.Fields(scanner.Text())
		if len(fields) == 0 {
			continue
		}
		switch fields[0] {
		case "rect":
			w, _ := strconv.Atoi(fields[1])
			h, _ := strconv.Atoi(fields[2])
			shapes = append(shapes, Shape{kind: rectKind, w: w, h: h})
		case "circle":
			r, _ := strconv.Atoi(fields[1])
			shapes = append(shapes, Shape{kind: circleKind, r: r})
		case "tri":
			a, _ := strconv.Atoi(fields[1])
			b, _ := strconv.Atoi(fields[2])
			shapes = append(shapes, Shape{kind: triKind, a: a, b: b})
		case "square":
			s, _ := strconv.Atoi(fields[1])
			shapes = append(shapes, Shape{kind: squareKind, s: s})
		default:
			os.Exit(1)
		}
	}

	formatResult(shapes)
	bench.Keep(totalArea(shapes))

	start := time.Now()
	var sum int64
	for range iters {
		sum += totalArea(shapes)
	}
	bench.Report(time.Since(start).Nanoseconds(), int64(iters), sum)
}
