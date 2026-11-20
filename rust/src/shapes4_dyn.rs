pub trait Shape {
    fn name(&self) -> &'static str;
    fn area(&self) -> i64;
}

pub struct Rect {
    pub w: i64,
    pub h: i64,
}

impl Shape for Rect {
    fn name(&self) -> &'static str {
        "rect"
    }
    fn area(&self) -> i64 {
        self.w * self.h
    }
}

pub struct Circle {
    pub r: i64,
}

impl Shape for Circle {
    fn name(&self) -> &'static str {
        "circle"
    }
    fn area(&self) -> i64 {
        3 * self.r * self.r
    }
}

pub struct Tri {
    pub a: i64,
    pub b: i64,
}

impl Shape for Tri {
    fn name(&self) -> &'static str {
        "tri"
    }
    fn area(&self) -> i64 {
        self.a * self.b / 2
    }
}

pub struct Square {
    pub s: i64,
}

impl Shape for Square {
    fn name(&self) -> &'static str {
        "square"
    }
    fn area(&self) -> i64 {
        self.s * self.s
    }
}
