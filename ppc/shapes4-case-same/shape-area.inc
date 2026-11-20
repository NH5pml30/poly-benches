#include "shape.h"

/*
 * Generalized functions. The base handlers cover the zero tag; the
 * specialization handlers below are selected from the hidden tag in
 * struct Shape. The compiler builds the dispatch tables at startup.
 */

int ShapeArea<struct Shape *s>() { return 0; }
int ShapeArea<Shape.rect *s>() { return s->rect.w * s->rect.h; }
int ShapeArea<Shape.circle *s>() { return 3 * s->circle.r * s->circle.r; }
int ShapeArea<Shape.trian *s>() { return s->trian.a * s->trian.b / 2; }
int ShapeArea<Shape.square *s>() { return s->square.s * s->square.s; }

const char *ShapeName<struct Shape *s>() { return "shape"; }
const char *ShapeName<Shape.rect *s>() { return "rect"; }
const char *ShapeName<Shape.circle *s>() { return "circle"; }
const char *ShapeName<Shape.trian *s>() { return "tri"; }
const char *ShapeName<Shape.square *s>() { return "square"; }
