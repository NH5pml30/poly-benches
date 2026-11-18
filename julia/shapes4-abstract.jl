include(joinpath(@__DIR__, "Bench.jl"))
using .Bench

abstract type Shape end

struct Rect <: Shape
    w::Int
    h::Int
end

struct Circle <: Shape
    r::Int
end

struct Tri <: Shape
    a::Int
    b::Int
end

struct Square <: Shape
    s::Int
end

area(s::Rect) = s.w * s.h
area(s::Circle) = 3 * s.r * s.r
area(s::Tri) = s.a * s.b ÷ 2
area(s::Square) = s.s * s.s

shape_name(::Rect) = "rect"
shape_name(::Circle) = "circle"
shape_name(::Tri) = "tri"
shape_name(::Square) = "square"

total_area(shapes) = sum(area, shapes)

function read_shapes(io)
    shapes = Shape[]
    for line in eachline(io)
        fields = split(line)
        isempty(fields) && continue
        kind = fields[1]
        if kind == "rect"
            push!(shapes, Rect(parse(Int, fields[2]), parse(Int, fields[3])))
        elseif kind == "circle"
            push!(shapes, Circle(parse(Int, fields[2])))
        elseif kind == "tri"
            push!(shapes, Tri(parse(Int, fields[2]), parse(Int, fields[3])))
        elseif kind == "square"
            push!(shapes, Square(parse(Int, fields[2])))
        else
            exit(1)
        end
    end
    shapes
end

function format_result(shapes)
    total = 0
    for shape in shapes
        a = area(shape)
        total += a
        println(shape_name(shape), " ", a)
    end
    println("total ", total)
end

function main()
    iters = parse(Int, ARGS[1])
    shapes = read_shapes(stdin)
    format_result(shapes)
    ns, acc = Bench.@measure iters total_area(shapes)
    Bench.dump_native((
        (total_area, Tuple{typeof(shapes)}),
        (Base._mapreduce,
         Tuple{typeof(area), typeof(+), Base.IndexLinear, typeof(shapes)}),
        (Base.mapreduce_impl,
         Tuple{typeof(area), typeof(+), typeof(shapes), Int, Int, Int}),
        (area, Tuple{Rect}),
        (area, Tuple{Circle}),
        (area, Tuple{Tri}),
        (area, Tuple{Square}),
    ))
    Bench.report(ns, iters, acc)
end

main()
