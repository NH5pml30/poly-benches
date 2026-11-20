use std::io::{self, BufRead};

use polybench::shapes4_dyn::{Circle, Rect, Square, Tri};

fn total_area(shapes: &[Box<dyn polybench::shapes4_dyn::Shape>]) -> i64 {
    shapes.iter().map(|shape| shape.area()).sum()
}

fn main() {
    let iters: u64 = std::env::args().nth(1).unwrap().parse().unwrap();

    let mut shapes: Vec<Box<dyn polybench::shapes4_dyn::Shape>> = Vec::new();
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
