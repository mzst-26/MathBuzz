-- turns an empty div of class pagebreak into a page break of the output format
function Div(el)
  if not el.classes:includes("pagebreak") then
    return nil
  end
  if FORMAT:match("docx") then
    return pandoc.RawBlock("openxml", '<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
  end
  if FORMAT:match("typst") then
    return pandoc.RawBlock("typst", "#pagebreak()")
  end
  if FORMAT:match("html") or FORMAT:match("epub") then
    return pandoc.RawBlock("html", '<div style="page-break-after: always;"></div>')
  end
  return {}
end
