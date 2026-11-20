#ifndef POLYBENCH_SHAPE_AREA_H
#define POLYBENCH_SHAPE_AREA_H

#include "shapes.h"

struct Shape;

struct ShapeVTable {
    const char *(*name)(const struct Shape *s);
    int (*area)(const struct Shape *s);
};

struct Shape {
    const struct ShapeVTable *vt;
    union {
        Rect rect;
        Circle circle;
        Tri trian;
        Square square;
    } u;
};

extern const struct ShapeVTable RECT_VT;
extern const struct ShapeVTable CIRCLE_VT;
extern const struct ShapeVTable TRI_VT;
extern const struct ShapeVTable SQUARE_VT;

#endif
