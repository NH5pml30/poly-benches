#include "shape.h"

int ShapeArea<struct Shape *s>() { return 0; }
int ShapeArea<Shape.rect *s>() { return s->rect.w*s->rect.h; }
int ShapeArea<Shape.circle *s>() { return 3*s->circle.r*s->circle.r; }

const char *ShapeName<struct Shape *s>() { return "shape"; }
const char *ShapeName<Shape.rect *s>() { return "rect"; }
const char *ShapeName<Shape.circle *s>() { return "circle"; }
