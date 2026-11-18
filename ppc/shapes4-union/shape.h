#ifndef POLYBENCH_SHAPE_H
#define POLYBENCH_SHAPE_H

#include "shapes.h"

/*
 * Inline PPC generalization. Alternatives share one fixed-size object, so a
 * plain `Shape shapes[N]` array can hold mixed specializations.
 */
typedef struct Shape {} union sizeof(sizeof(Rect)) {
    struct Rect rect;
    struct Circle circle;
    struct Tri trian;
    struct Square square;
} Shape;

int ShapeArea<struct Shape *s>();
const char *ShapeName<struct Shape *s>();

#endif
