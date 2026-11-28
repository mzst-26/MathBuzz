// a compare and contrast table, the first column holds the row names
#let data = json(sys.inputs.data)
#set page(paper: "a4", flipped: true, margin: 1.5cm)
#set text(size: 10.5pt)
#text(weight: "bold", size: 15pt)[#data.title]
#v(3mm)
#table(
  columns: data.columns.len() + 1,
  inset: 6pt,
  fill: (x, y) => if y == 0 or x == 0 { luma(235) } else { white },
  [], ..data.columns.map(c => [*#c*]),
  ..data.rows.map(r => ([*#r.name*], ..r.cells)).flatten()
)
