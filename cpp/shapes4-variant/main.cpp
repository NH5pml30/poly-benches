#include <iostream>
#include <string>
#include <variant>
#include <vector>

#include "../shapes.h"
#include "bench.hpp"

using Shape = std::variant<Rect, Circle, Tri, Square>;

static const char *shape_name(const Shape &s) {
    return std::visit([](const auto &shape) { return shape.name(); }, s);
}

static int shape_area(const Shape &s) {
    return std::visit([](const auto &shape) { return shape.area(); }, s);
}

static long long total_area(const std::vector<Shape> &shapes) {
    long long total = 0;
    for (const auto &shape : shapes) {
        total += std::visit([](const auto &s) { return s.area(); }, shape);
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
        if (kind == "rect") {
            int w, h;
            std::cin >> w >> h;
            shapes.emplace_back(Rect{w, h});
        } else if (kind == "circle") {
            int r;
            std::cin >> r;
            shapes.emplace_back(Circle{r});
        } else if (kind == "tri") {
            int a, b;
            std::cin >> a >> b;
            shapes.emplace_back(Tri{a, b});
        } else if (kind == "square") {
            int s;
            std::cin >> s;
            shapes.emplace_back(Square{s});
        } else {
            return 1;
        }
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
