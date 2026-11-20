#include <iostream>
#include <memory>
#include <string>
#include <vector>

#include "bench.hpp"
#include "shape-area.h"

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
