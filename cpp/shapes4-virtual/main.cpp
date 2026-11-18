#include <iostream>
#include <memory>
#include <string>
#include <vector>

#include "bench.hpp"

struct Shape {
    virtual ~Shape() = default;
    virtual const char *name() const = 0;
    virtual int area() const = 0;
};

struct Rect final : Shape {
    Rect(int w, int h) : w(w), h(h) {}
    const char *name() const override { return "rect"; }
    int area() const override { return w * h; }
    int w, h;
};

struct Circle final : Shape {
    explicit Circle(int r) : r(r) {}
    const char *name() const override { return "circle"; }
    int area() const override { return 3 * r * r; }
    int r;
};

struct Tri final : Shape {
    Tri(int a, int b) : a(a), b(b) {}
    const char *name() const override { return "tri"; }
    int area() const override { return a * b / 2; }
    int a, b;
};

struct Square final : Shape {
    explicit Square(int s) : s(s) {}
    const char *name() const override { return "square"; }
    int area() const override { return s * s; }
    int s;
};

static long long total_area(const std::vector<std::unique_ptr<Shape>> &shapes) {
    long long total = 0;
    for (const auto &shape : shapes) {
        total += shape->area();
    }
    return total;
}

int main(int argc, char **argv) {
    if (argc != 2) {
        return 2;
    }
    const long long iters = std::stoll(argv[1]);
    if (iters < 1) {
        return 2;
    }

    std::vector<std::unique_ptr<Shape>> shapes;
    std::string kind;

    while (std::cin >> kind) {
        if (kind == "rect") {
            int w, h;
            std::cin >> w >> h;
            shapes.push_back(std::make_unique<Rect>(w, h));
        } else if (kind == "circle") {
            int r;
            std::cin >> r;
            shapes.push_back(std::make_unique<Circle>(r));
        } else if (kind == "tri") {
            int a, b;
            std::cin >> a >> b;
            shapes.push_back(std::make_unique<Tri>(a, b));
        } else if (kind == "square") {
            int s;
            std::cin >> s;
            shapes.push_back(std::make_unique<Square>(s));
        } else {
            return 1;
        }
    }

    int total = 0;
    for (const auto &shape : shapes) {
        const int area = shape->area();
        total += area;
        std::cout << shape->name() << ' ' << area << '\n';
    }
    std::cout << "total " << total << '\n';

    BENCH(iters, total_area(shapes));
    return 0;
}
