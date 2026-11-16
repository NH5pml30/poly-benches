#ifndef POLYBENCH_SHAPE_H
#define POLYBENCH_SHAPE_H

typedef struct Rect { int w, h; } Rect;
typedef struct Circle { int r; } Circle;
typedef struct Tri { int a, b; } Tri;

/*
 * PPC generalization with a hidden runtime specialization tag.
 * Specialization members use ppchibicc's named-alternative syntax.
 */
typedef struct Shape {} case {
    struct Rect rect;
    struct Circle circle;
    struct Tri trian;
} Shape;

int ShapeArea<struct Shape *s>();
const char *ShapeName<struct Shape *s>();

#endif
