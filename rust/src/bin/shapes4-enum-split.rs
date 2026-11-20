use std::io::{self, BufRead};

enum Shape {
    Rect { w: i64, h: i64 },
    Circle { r: i64 },
    Tri { a: i64, b: i64 },
    Square { s: i64 },
}

impl Shape {
    #[inline(never)]
    fn name(&self) -> &'static str {
        match self {
            Shape::Rect { .. } => "rect",
            Shape::Circle { .. } => "circle",
            Shape::Tri { .. } => "tri",
            Shape::Square { .. } => "square",
        }
    }

    #[inline(never)]
    fn area(&self) -> i64 {
        match *self {
            Shape::Rect { w, h } => w * h,
            Shape::Circle { r } => 3 * r * r,
            Shape::Tri { a, b } => a * b / 2,
            Shape::Square { s } => s * s,
        }
    }
}

fn total_area(shapes: &[Shape]) -> i64 {
    shapes.iter().map(|shape| shape.area()).sum()
}

fn main() {
    let iters: u64 = std::env::args().nth(1).unwrap().parse().unwrap();

    let mut shapes = Vec::new();
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace();
        let Some(kind) = fields.next() else {
            continue;
        };
        let shape = match kind {
            "rect" => {
                let w = fields.next().unwrap().parse().unwrap();
                let h = fields.next().unwrap().parse().unwrap();
                Shape::Rect { w, h }
            }
            "circle" => {
                let r = fields.next().unwrap().parse().unwrap();
                Shape::Circle { r }
            }
            "tri" => {
                let a = fields.next().unwrap().parse().unwrap();
                let b = fields.next().unwrap().parse().unwrap();
                Shape::Tri { a, b }
            }
            "square" => {
                let s = fields.next().unwrap().parse().unwrap();
                Shape::Square { s }
            }
            _ => std::process::exit(1),
        };
        shapes.push(shape);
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
