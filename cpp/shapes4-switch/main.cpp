#include <iostream>
#include <string>
#include <vector>

#include "../shapes.h"
#include "bench.hpp"

enum ShapeKind { RECT, CIRCLE, TRI, SQUARE };

struct Shape {
    ShapeKind kind;
    union {
        Rect rect;
        Circle circle;
        Tri trian;
        Square square;
    };
};

static const char *shape_name(const Shape &s) {
    switch (s.kind) {
    case RECT: return s.rect.name();
    case CIRCLE: return s.circle.name();
    case TRI: return s.trian.name();
    case SQUARE: return s.square.name();
    }
    return "shape";
}

static int shape_area(const Shape &s) {
    switch (s.kind) {
    case RECT: return s.rect.area();
    case CIRCLE: return s.circle.area();
    case TRI: return s.trian.area();
    case SQUARE: return s.square.area();
    }
    return 0;
}

static long long total_area(const std::vector<Shape> &shapes) {
    long long total = 0;
    for (const auto &shape : shapes) {
        total += shape_area(shape);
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

    std::vector<Shape> shapes;
    std::string kind;

    while (std::cin >> kind) {
        Shape s{};
        if (kind == "rect") {
            s.kind = RECT;
            std::cin >> s.rect.w >> s.rect.h;
        } else if (kind == "circle") {
            s.kind = CIRCLE;
            std::cin >> s.circle.r;
        } else if (kind == "tri") {
            s.kind = TRI;
            std::cin >> s.trian.a >> s.trian.b;
        } else if (kind == "square") {
            s.kind = SQUARE;
            std::cin >> s.square.s;
        } else {
            return 1;
        }
        shapes.push_back(s);
    }

    int total = 0;
    for (const auto &shape : shapes) {
        const int area = shape_area(shape);
        total += area;
        std::cout << shape_name(shape) << ' ' << area << '\n';
    }
    std::cout << "total " << total << '\n';

    BENCH(iters, total_area(shapes));
    return 0;
}
