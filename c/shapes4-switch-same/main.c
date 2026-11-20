#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "bench.h"
#include "shapes.h"

enum shape_kind { RECT, CIRCLE, TRI, SQUARE };

struct Shape {
    enum shape_kind kind;
    union {
        Rect rect;
        Circle circle;
        Tri trian;
        Square square;
    } u;
};

static const char *shape_name(const struct Shape *s) {
    switch (s->kind) {
    case RECT: return "rect";
    case CIRCLE: return "circle";
    case TRI: return "tri";
    case SQUARE: return "square";
    }
    return "shape";
}

static int shape_area(const struct Shape *s) {
    switch (s->kind) {
    case RECT: return s->u.rect.w * s->u.rect.h;
    case CIRCLE: return 3 * s->u.circle.r * s->u.circle.r;
    case TRI: return s->u.trian.a * s->u.trian.b / 2;
    case SQUARE: return s->u.square.s * s->u.square.s;
    }
    return 0;
}

static long long total_area(const struct Shape *shapes, int n) {
    long long total = 0;
    for (int i = 0; i < n; ++i) {
        total += shape_area(&shapes[i]);
    }
    return total;
}

int main(int argc, char **argv) {
    if (argc != 2) {
        return 2;
    }
    const long long iters = atoll(argv[1]);
    if (iters < 1) {
        return 2;
    }

    struct Shape shapes[128];
    int n = 0;
    char kind[16];

    while (scanf("%15s", kind) == 1) {
        struct Shape *s = &shapes[n++];
        if (strcmp(kind, "rect") == 0) {
            s->kind = RECT;
            if (scanf("%d %d", &s->u.rect.w, &s->u.rect.h) != 2) return 1;
        } else if (strcmp(kind, "circle") == 0) {
            s->kind = CIRCLE;
            if (scanf("%d", &s->u.circle.r) != 1) return 1;
        } else if (strcmp(kind, "tri") == 0) {
            s->kind = TRI;
            if (scanf("%d %d", &s->u.trian.a, &s->u.trian.b) != 2) return 1;
        } else if (strcmp(kind, "square") == 0) {
            s->kind = SQUARE;
            if (scanf("%d", &s->u.square.s) != 1) return 1;
        } else {
            return 1;
        }
    }

    int total = 0;
    for (int i = 0; i < n; ++i) {
        int area = shape_area(&shapes[i]);
        total += area;
        printf("%s %d\n", shape_name(&shapes[i]), area);
    }
    printf("total %d\n", total);

    BENCH(iters, total_area(shapes, n));
    return 0;
}
