#include "shape-area.h"

static const char *rect_name(const struct Shape *s) {
    (void)s;
    return "rect";
}

static const char *circle_name(const struct Shape *s) {
    (void)s;
    return "circle";
}

static const char *tri_name(const struct Shape *s) {
    (void)s;
    return "tri";
}

static const char *square_name(const struct Shape *s) {
    (void)s;
    return "square";
}

static int rect_area(const struct Shape *s) {
    return s->u.rect.w * s->u.rect.h;
}

static int circle_area(const struct Shape *s) {
    return 3 * s->u.circle.r * s->u.circle.r;
}

static int tri_area(const struct Shape *s) {
    return s->u.trian.a * s->u.trian.b / 2;
}

static int square_area(const struct Shape *s) {
    return s->u.square.s * s->u.square.s;
}

const struct ShapeVTable RECT_VT = {rect_name, rect_area};
const struct ShapeVTable CIRCLE_VT = {circle_name, circle_area};
const struct ShapeVTable TRI_VT = {tri_name, tri_area};
const struct ShapeVTable SQUARE_VT = {square_name, square_area};
