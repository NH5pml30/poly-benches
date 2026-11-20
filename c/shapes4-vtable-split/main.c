#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "bench.h"
#include "shape-area.h"

static long long total_area(struct Shape *const *shapes, int n) {
    long long total = 0;
    for (int i = 0; i < n; ++i) {
        total += shapes[i]->vt->area(shapes[i]);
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

    struct Shape *shapes[128];
    int n = 0;
    char kind[16];

    while (scanf("%15s", kind) == 1) {
        struct Shape *s = malloc(sizeof(*s));
        if (s == NULL) {
            return 1;
        }
        if (strcmp(kind, "rect") == 0) {
            s->vt = &RECT_VT;
            if (scanf("%d %d", &s->u.rect.w, &s->u.rect.h) != 2) return 1;
        } else if (strcmp(kind, "circle") == 0) {
            s->vt = &CIRCLE_VT;
            if (scanf("%d", &s->u.circle.r) != 1) return 1;
        } else if (strcmp(kind, "tri") == 0) {
            s->vt = &TRI_VT;
            if (scanf("%d %d", &s->u.trian.a, &s->u.trian.b) != 2) return 1;
        } else if (strcmp(kind, "square") == 0) {
            s->vt = &SQUARE_VT;
            if (scanf("%d", &s->u.square.s) != 1) return 1;
        } else {
            return 1;
        }
        shapes[n++] = s;
    }

    int total = 0;
    for (int i = 0; i < n; ++i) {
        int area = shapes[i]->vt->area(shapes[i]);
        total += area;
        printf("%s %d\n", shapes[i]->vt->name(shapes[i]), area);
    }
    printf("total %d\n", total);

    BENCH(iters, total_area(shapes, n));

    for (int i = 0; i < n; ++i) {
        free(shapes[i]);
    }
    return 0;
}
