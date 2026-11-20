#include "shapes.h"

int Rect::area() const { return w * h; }
const char *Rect::name() const { return "rect"; }

int Circle::area() const { return 3 * r * r; }
const char *Circle::name() const { return "circle"; }

int Tri::area() const { return a * b / 2; }
const char *Tri::name() const { return "tri"; }

int Square::area() const { return s * s; }
const char *Square::name() const { return "square"; }
