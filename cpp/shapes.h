#ifndef POLYBENCH_SHAPES_HPP
#define POLYBENCH_SHAPES_HPP

struct Rect {
    int w, h;
    int area() const { return w * h; }
    const char *name() const { return "rect"; }
};

struct Circle {
    int r;
    int area() const { return 3 * r * r; }
    const char *name() const { return "circle"; }
};

struct Tri {
    int a, b;
    int area() const { return a * b / 2; }
    const char *name() const { return "tri"; }
};

struct Square {
    int s;
    int area() const { return s * s; }
    const char *name() const { return "square"; }
};

#endif
