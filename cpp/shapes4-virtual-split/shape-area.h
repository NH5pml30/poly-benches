#ifndef POLYBENCH_SHAPE_AREA_HPP
#define POLYBENCH_SHAPE_AREA_HPP

struct Shape {
    virtual ~Shape() = default;
    virtual const char *name() const = 0;
    virtual int area() const = 0;
};

struct Rect final : Shape {
    Rect(int w, int h);
    const char *name() const override;
    int area() const override;
    int w, h;
};

struct Circle final : Shape {
    explicit Circle(int r);
    const char *name() const override;
    int area() const override;
    int r;
};

struct Tri final : Shape {
    Tri(int a, int b);
    const char *name() const override;
    int area() const override;
    int a, b;
};

struct Square final : Shape {
    explicit Square(int s);
    const char *name() const override;
    int area() const override;
    int s;
};

#endif
