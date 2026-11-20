#include "shape-area.h"

Rect::Rect(int w, int h) : w(w), h(h) {}
const char *Rect::name() const { return "rect"; }
int Rect::area() const { return w * h; }

Circle::Circle(int r) : r(r) {}
const char *Circle::name() const { return "circle"; }
int Circle::area() const { return 3 * r * r; }

Tri::Tri(int a, int b) : a(a), b(b) {}
const char *Tri::name() const { return "tri"; }
int Tri::area() const { return a * b / 2; }

Square::Square(int s) : s(s) {}
const char *Square::name() const { return "square"; }
int Square::area() const { return s * s; }
