import cadquery as cq
result = (
    cq.Workplane("XY")
    .circle(25)
    .workplane(offset=100)
    .center(0, 0)
    .circle(0.001)
    .loft()
)