use std::io::{self, BufRead};

use polybench::shapes4_enum::Shape;

fn total_area(shapes: &[polybench::shapes4_enum::Shape]) -> i64 {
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
