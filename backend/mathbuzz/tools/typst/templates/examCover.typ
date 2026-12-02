// a cover sheet for a timed practice paper
#let data = json(sys.inputs.data)
#set page(paper: "a4", margin: 2.5cm)
#set text(size: 12pt)
#align(center)[
  #text(weight: "bold", size: 22pt)[#data.title] \
  #v(4mm)
  Time allowed: #data.minutes minutes #h(1cm) Total marks: #data.marks
]
#v(1cm)
*Instructions*
#for line in data.instructions [
  - #line
]
#v(1cm)
Name: #box(width: 8cm, stroke: (bottom: 0.5pt), height: 1.2em)
