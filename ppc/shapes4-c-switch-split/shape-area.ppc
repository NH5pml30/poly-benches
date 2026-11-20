#include "shape-area.h"

const char *shape_name(const struct Shape *s) {
    switch (s->kind) {
    case RECT: return "rect";
    case CIRCLE: return "circle";
    case TRI: return "tri";
    case SQUARE: return "square";
    }
    return "shape";
}

int shape_area(const struct Shape *s) {
    switch (s->kind) {
    case RECT: return s->u.rect.w * s->u.rect.h;
    case CIRCLE: return 3 * s->u.circle.r * s->u.circle.r;
    case TRI: return s->u.trian.a * s->u.trian.b / 2;
    case SQUARE: return s->u.square.s * s->u.square.s;
    }
    return 0;
}
