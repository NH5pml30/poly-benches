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

type Shape interface {
	Name() string
	Area() int
}

type Rect struct{ W, H int }

func (Rect) Name() string { return "rect" }
func (r Rect) Area() int  { return r.W * r.H }

type Circle struct{ R int }

func (Circle) Name() string { return "circle" }
func (c Circle) Area() int  { return 3 * c.R * c.R }

type Tri struct{ A, B int }

func (Tri) Name() string { return "tri" }
func (t Tri) Area() int  { return t.A * t.B / 2 }

type Square struct{ S int }

func (Square) Name() string { return "square" }
func (s Square) Area() int  { return s.S * s.S }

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
			shapes = append(shapes, Rect{W: w, H: h})
		case "circle":
			r, _ := strconv.Atoi(fields[1])
			shapes = append(shapes, Circle{R: r})
		case "tri":
			a, _ := strconv.Atoi(fields[1])
			b, _ := strconv.Atoi(fields[2])
			shapes = append(shapes, Tri{A: a, B: b})
		case "square":
			s, _ := strconv.Atoi(fields[1])
			shapes = append(shapes, Square{S: s})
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
