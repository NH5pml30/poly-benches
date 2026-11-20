#ifndef POLYBENCH_SHAPE_H
#define POLYBENCH_SHAPE_H

#include "shapes.h"

/*
 * PPC generalization with a hidden runtime specialization tag.
 * Specialization members use ppchibicc's named-alternative syntax.
 */
typedef struct Shape {} case {
    struct Rect rect;
    struct Circle circle;
    struct Tri trian;
    struct Square square;
} Shape;

int ShapeArea<struct Shape *s>();
const char *ShapeName<struct Shape *s>();

#endif
