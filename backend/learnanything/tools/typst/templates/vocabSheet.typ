// a vocabulary sheet in columns
#let data = json(sys.inputs.data)
#set page(paper: "a4", margin: 1.5cm)
#set text(size: 10.5pt)
#text(weight: "bold", size: 15pt)[#data.title]
#v(3mm)
#columns(data.columns)[
  #for item in data.entries [
    *#item.word* #if item.ipa != "" [ /#item.ipa/] \
    #item.gloss \
    #if item.example != "" [#emph[#item.example]] \ \
  ]
]
