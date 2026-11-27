#include "shape.h"

int ShapeArea<struct Shape *s>() { return 0; }
int ShapeArea<Shape.rect *s>() { return s->rect.w*s->rect.h; }
int ShapeArea<Shape.circle *s>() { return 3*s->circle.r*s->circle.r; }
int ShapeArea<Shape.trian *s>() { return s->trian.a*s->trian.b/2; }
int ShapeArea<Shape.square *s>() { return s->square.s*s->square.s; }
int ShapeArea<Shape.pentagon *s>() { return s->pentagon.a*s->pentagon.b; }
int ShapeArea<Shape.hexagon *s>() { return s->hexagon.a*s->hexagon.b+s->hexagon.a; }
int ShapeArea<Shape.ellipse *s>() { return 3*s->ellipse.a*s->ellipse.b; }
int ShapeArea<Shape.trapezoid *s>() { return (s->trapezoid.a+s->trapezoid.b)*2; }
int ShapeArea<Shape.rhombus *s>() { return s->rhombus.a*s->rhombus.b/2; }
int ShapeArea<Shape.kite *s>() { return s->kite.a*s->kite.b+s->kite.b; }

const char *ShapeName<struct Shape *s>() { return "shape"; }
const char *ShapeName<Shape.rect *s>() { return "rect"; }
const char *ShapeName<Shape.circle *s>() { return "circle"; }
const char *ShapeName<Shape.trian *s>() { return "tri"; }
const char *ShapeName<Shape.square *s>() { return "square"; }
const char *ShapeName<Shape.pentagon *s>() { return "pentagon"; }
const char *ShapeName<Shape.hexagon *s>() { return "hexagon"; }
const char *ShapeName<Shape.ellipse *s>() { return "ellipse"; }
const char *ShapeName<Shape.trapezoid *s>() { return "trapezoid"; }
const char *ShapeName<Shape.rhombus *s>() { return "rhombus"; }
const char *ShapeName<Shape.kite *s>() { return "kite"; }
