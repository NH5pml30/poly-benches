#include "shape-area.h"

const char *shape_name(const Shape &s) {
    return std::visit([](const auto &shape) { return shape.name(); }, s);
}

int shape_area(const Shape &s) {
    return std::visit([](const auto &shape) { return shape.area(); }, s);
}
