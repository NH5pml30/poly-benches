#ifndef POLYBENCH_SHAPES_HPP
#define POLYBENCH_SHAPES_HPP

struct Rect {
    int w, h;
    int area() const;
    const char *name() const;
};

struct Circle {
    int r;
    int area() const;
    const char *name() const;
};

struct Tri {
    int a, b;
    int area() const;
    const char *name() const;
};

struct Square {
    int s;
    int area() const;
    const char *name() const;
};

#endif
