#ifndef POLYBENCH_SHAPE_AREA_HPP
#define POLYBENCH_SHAPE_AREA_HPP

#include "../shapes.h"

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

const char *shape_name(const Shape &s);
int shape_area(const Shape &s);

#endif
