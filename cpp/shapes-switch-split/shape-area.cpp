#include "shape-area.h"

const char *shape_name(const Shape &s) {
    switch (s.kind) {
    case RECT: return s.rect.name();
    case CIRCLE: return s.circle.name();
    case TRI: return s.trian.name();
    }
    return "shape";
}

int shape_area(const Shape &s) {
    switch (s.kind) {
    case RECT: return s.rect.area();
    case CIRCLE: return s.circle.area();
    case TRI: return s.trian.area();
    }
    return 0;
}
