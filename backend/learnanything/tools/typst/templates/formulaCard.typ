// a formula card, params come from params.json, text is never parsed as markup
#let data = json(sys.inputs.data)
#set page(width: 12cm, height: auto, margin: 8mm)
#set text(size: 12pt)
#align(center)[#text(weight: "bold", size: 14pt)[#data.name]]
#v(4mm)
#align(center)[#eval("$ " + data.formula + " $")]
#v(4mm)
#for item in data.symbols [
  #eval("$" + item.sym + "$") #h(2mm) #item.meaning #if item.unit != "" [ (#item.unit)] \
]
