use std::io::{self, BufRead};

trait Shape {
    fn name(&self) -> &'static str;
    fn area(&self) -> i64;
}

struct Rect {
    w: i64,
    h: i64,
}

impl Shape for Rect {
    fn name(&self) -> &'static str {
        "rect"
    }
    fn area(&self) -> i64 {
        self.w * self.h
    }
}

struct Circle {
    r: i64,
}

impl Shape for Circle {
    fn name(&self) -> &'static str {
        "circle"
    }
    fn area(&self) -> i64 {
        3 * self.r * self.r
    }
}

struct Tri {
    a: i64,
    b: i64,
}

impl Shape for Tri {
    fn name(&self) -> &'static str {
        "tri"
    }
    fn area(&self) -> i64 {
        self.a * self.b / 2
    }
}

struct Square {
    s: i64,
}

impl Shape for Square {
    fn name(&self) -> &'static str {
        "square"
    }
    fn area(&self) -> i64 {
        self.s * self.s
    }
}

fn total_area(shapes: &[Box<dyn Shape>]) -> i64 {
    shapes.iter().map(|shape| shape.area()).sum()
}

fn main() {
    let iters: u64 = std::env::args().nth(1).unwrap().parse().unwrap();

    let mut shapes: Vec<Box<dyn Shape>> = Vec::new();
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace();
        let Some(kind) = fields.next() else {
            continue;
        };
        match kind {
            "rect" => {
                let w = fields.next().unwrap().parse().unwrap();
                let h = fields.next().unwrap().parse().unwrap();
                shapes.push(Box::new(Rect { w, h }));
            }
            "circle" => {
                let r = fields.next().unwrap().parse().unwrap();
                shapes.push(Box::new(Circle { r }));
            }
            "tri" => {
                let a = fields.next().unwrap().parse().unwrap();
                let b = fields.next().unwrap().parse().unwrap();
                shapes.push(Box::new(Tri { a, b }));
            }
            "square" => {
                let s = fields.next().unwrap().parse().unwrap();
                shapes.push(Box::new(Square { s }));
            }
            _ => std::process::exit(1),
        }
    }

    let mut total = 0;
    for shape in &shapes {
        let area = shape.area();
        total += area;
        println!("{} {}", shape.name(), area);
    }
    println!("total {}", total);

    polybench::bench!(iters, total_area(&shapes));
}
