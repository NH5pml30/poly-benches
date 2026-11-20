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

static int rect_area(const struct Shape *s) {
    return s->u.rect.w * s->u.rect.h;
}

static int circle_area(const struct Shape *s) {
    return 3 * s->u.circle.r * s->u.circle.r;
}

static int tri_area(const struct Shape *s) {
    return s->u.trian.a * s->u.trian.b / 2;
}

const struct ShapeVTable RECT_VT = {rect_name, rect_area};
const struct ShapeVTable CIRCLE_VT = {circle_name, circle_area};
const struct ShapeVTable TRI_VT = {tri_name, tri_area};
