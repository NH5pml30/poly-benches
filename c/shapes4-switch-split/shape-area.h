#ifndef POLYBENCH_SHAPE_AREA_H
#define POLYBENCH_SHAPE_AREA_H

#include "shapes.h"

enum shape_kind { RECT, CIRCLE, TRI, SQUARE };

struct Shape {
    enum shape_kind kind;
    union {
        Rect rect;
        Circle circle;
        Tri trian;
        Square square;
    } u;
};

const char *shape_name(const struct Shape *s);
int shape_area(const struct Shape *s);

#endif
