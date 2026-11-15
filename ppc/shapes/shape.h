#ifndef POLYBENCH_SHAPE_H
#define POLYBENCH_SHAPE_H

typedef struct Rect { int w, h; } Rect;
typedef struct Circle { int r; } Circle;
typedef struct Tri { int a, b; } Tri;

/*
 * PPC generalization with a hidden runtime specialization tag.
 *
 * The common `color` field is unused by the benchmark. It is present because
 * the current PPC parser asserts on an empty common body.
 */
struct Shape { int color; } case {
    struct Rect;
    struct Circle;
    struct Tri;
};

int ShapeArea<struct Shape *s>();
const char *ShapeName<struct Shape *s>();

#endif
