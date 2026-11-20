#ifndef POLYBENCH_SHAPE_AREA_HPP
#define POLYBENCH_SHAPE_AREA_HPP

#include <variant>

#include "shapes.h"

using Shape = std::variant<Rect, Circle, Tri, Square>;

const char *shape_name(const Shape &s);
int shape_area(const Shape &s);

#endif
