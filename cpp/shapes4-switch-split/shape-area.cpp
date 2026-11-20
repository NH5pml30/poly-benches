#include "shape-area.h"

const char *shape_name(const Shape &s) {
    switch (s.kind) {
    case RECT: return s.rect.name();
    case CIRCLE: return s.circle.name();
    case TRI: return s.trian.name();
    case SQUARE: return s.square.name();
    }
    return "shape";
}

int shape_area(const Shape &s) {
    switch (s.kind) {
    case RECT: return s.rect.area();
    case CIRCLE: return s.circle.area();
    case TRI: return s.trian.area();
    case SQUARE: return s.square.area();
    }
    return 0;
}
