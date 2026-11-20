pub enum Shape {
    Rect { w: i64, h: i64 },
    Circle { r: i64 },
    Tri { a: i64, b: i64 },
    Square { s: i64 },
}

impl Shape {
    #[inline(never)]
    pub fn name(&self) -> &'static str {
        match self {
            Shape::Rect { .. } => "rect",
            Shape::Circle { .. } => "circle",
            Shape::Tri { .. } => "tri",
            Shape::Square { .. } => "square",
        }
    }

    #[inline(never)]
    pub fn area(&self) -> i64 {
        match *self {
            Shape::Rect { w, h } => w * h,
            Shape::Circle { r } => 3 * r * r,
            Shape::Tri { a, b } => a * b / 2,
            Shape::Square { s } => s * s,
        }
    }
}
