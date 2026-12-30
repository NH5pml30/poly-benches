#ifndef POLYBENCH_OVERLAP_GEOMETRY_H
#define POLYBENCH_OVERLAP_GEOMETRY_H

typedef struct Disk { int x, y, r; } Disk;
typedef struct Rect { int x0, y0, x1, y1; } Rect;
typedef struct Point { int x, y; } Point;
typedef struct HSegment { int x0, x1, y; } HSegment;
typedef struct VSegment { int x, y0, y1; } VSegment;

static inline int distance2(int ax, int ay, int bx, int by) {
    int dx = ax - bx, dy = ay - by;
    return dx * dx + dy * dy;
}

static inline int clamp(int x, int lo, int hi) {
    return x < lo ? lo : x > hi ? hi : x;
}

static inline int overlap_disk_disk(const Disk *a, const Disk *b) {
    int r = a->r + b->r;
    return distance2(a->x, a->y, b->x, b->y) <= r * r;
}

static inline int overlap_disk_rect(const Disk *a, const Rect *b) {
    int x = clamp(a->x, b->x0, b->x1), y = clamp(a->y, b->y0, b->y1);
    return distance2(a->x, a->y, x, y) <= a->r * a->r;
}

static inline int overlap_rect_disk(const Rect *a, const Disk *b) {
    return overlap_disk_rect(b, a);
}

static inline int overlap_rect_rect(const Rect *a, const Rect *b) {
    return a->x0 <= b->x1 && b->x0 <= a->x1 && a->y0 <= b->y1 && b->y0 <= a->y1;
}

static inline int overlap_disk_point(const Disk *a, const Point *b) {
    return distance2(a->x, a->y, b->x, b->y) <= a->r * a->r;
}

static inline int overlap_point_disk(const Point *a, const Disk *b) {
    return overlap_disk_point(b, a);
}

static inline int overlap_rect_point(const Rect *a, const Point *b) {
    return a->x0 <= b->x && b->x <= a->x1 && a->y0 <= b->y && b->y <= a->y1;
}

static inline int overlap_point_rect(const Point *a, const Rect *b) {
    return overlap_rect_point(b, a);
}

static inline int overlap_point_point(const Point *a, const Point *b) {
    return a->x == b->x && a->y == b->y;
}

static inline Rect hsegment_rect(const HSegment *s) {
    Rect rect = {s->x0, s->y, s->x1, s->y};
    return rect;
}

static inline Rect vsegment_rect(const VSegment *s) {
    Rect rect = {s->x, s->y0, s->x, s->y1};
    return rect;
}

static inline int overlap_disk_hsegment(const Disk *a, const HSegment *b) {
    Rect rect = hsegment_rect(b);
    return overlap_disk_rect(a, &rect);
}

static inline int overlap_hsegment_disk(const HSegment *a, const Disk *b) {
    return overlap_disk_hsegment(b, a);
}

static inline int overlap_rect_hsegment(const Rect *a, const HSegment *b) {
    Rect rect = hsegment_rect(b);
    return overlap_rect_rect(a, &rect);
}

static inline int overlap_hsegment_rect(const HSegment *a, const Rect *b) {
    return overlap_rect_hsegment(b, a);
}

static inline int overlap_hsegment_point(const HSegment *a, const Point *b) {
    Rect rect = hsegment_rect(a);
    return overlap_rect_point(&rect, b);
}

static inline int overlap_point_hsegment(const Point *a, const HSegment *b) {
    return overlap_hsegment_point(b, a);
}

static inline int overlap_disk_vsegment(const Disk *a, const VSegment *b) {
    Rect rect = vsegment_rect(b);
    return overlap_disk_rect(a, &rect);
}

static inline int overlap_vsegment_disk(const VSegment *a, const Disk *b) {
    return overlap_disk_vsegment(b, a);
}

static inline int overlap_rect_vsegment(const Rect *a, const VSegment *b) {
    Rect rect = vsegment_rect(b);
    return overlap_rect_rect(a, &rect);
}

static inline int overlap_vsegment_rect(const VSegment *a, const Rect *b) {
    return overlap_rect_vsegment(b, a);
}

static inline int overlap_vsegment_point(const VSegment *a, const Point *b) {
    Rect rect = vsegment_rect(a);
    return overlap_rect_point(&rect, b);
}

static inline int overlap_point_vsegment(const Point *a, const VSegment *b) {
    return overlap_vsegment_point(b, a);
}

static inline int overlap_hsegment_hsegment(const HSegment *a, const HSegment *b) {
    Rect rect = hsegment_rect(a);
    return overlap_rect_hsegment(&rect, b);
}

static inline int overlap_hsegment_vsegment(const HSegment *a, const VSegment *b) {
    Rect rect = hsegment_rect(a);
    return overlap_rect_vsegment(&rect, b);
}

static inline int overlap_vsegment_hsegment(const VSegment *a, const HSegment *b) {
    return overlap_hsegment_vsegment(b, a);
}

static inline int overlap_vsegment_vsegment(const VSegment *a, const VSegment *b) {
    Rect rect = vsegment_rect(a);
    return overlap_rect_vsegment(&rect, b);
}

#endif
