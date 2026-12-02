// a worked example, the last steps can be hidden so the student fills them in
#let data = json(sys.inputs.data)
#set page(paper: "a4", margin: 2cm)
#set text(size: 11pt)
#text(weight: "bold", size: 15pt)[#data.title]
#v(3mm)
#data.problem
#v(4mm)
#let n = data.steps.len()
#for (i, step) in data.steps.enumerate() [
  #if i < data.fadeFrom [
    *Step #(i + 1).* #step.line \ #text(fill: gray)[#step.reason] \ \
  ] else [
    *Step #(i + 1).* #box(width: 70%, stroke: (bottom: 0.5pt), height: 1.2em) \ \
  ]
]
