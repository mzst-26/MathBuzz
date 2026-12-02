#the tools MathBuzz uses, in one place, every other tool keeps its code but is hidden and never installed
mathsTools = (
    "sympy",       #exact algebra, calculus, equation solving, checks answers
    "jupyter",     #runs python notebooks with plots
    "graphviz",    #diagrams of structures and proofs
    "typst",       #typeset maths documents and worksheets
    "pandoc",      #converts notes and worksheets, LaTeX maths included
    "ffmpeg",      #turns animations into video
    "manim",       #animated maths explanations
    "octave",      #numerical computing
    "rlang",       #statistics
    "anki",        #flash card export
    "tesseract",   #reads maths from photos of handwritten work
    "jsxgraph",    #interactive graphs and geometry in the browser
    "mermaid",     #flow charts in the browser
    "excalidraw",  #whiteboard in the browser
)
#not maths: music, chemistry, maps, notes, office files, language and speech tools
droppedTools = ("abcjs", "blender", "kiwix", "languagetool", "leaflet", "libreoffice", "lilypond", "mol3d",
                "obsidian", "rdkit", "whisper")
#tools that need a lot of memory or disk, skipped by the automatic install on a small computer
heavyTools = ("manim", "blender", "whisper")
#large installs that stay on the Tools page but are installed only when the student asks, never by the start script
onDemandTools = ("jupyter", "octave", "rlang")
#less memory than this in gigabytes is a small computer
smallComputerGb = 8


#true when a tool belongs to MathBuzz
def isMathsTool(toolId):
    return toolId in mathsTools


#the maths tools to install on a computer with this much memory, the heavy ones only when it has enough
def installSet(memoryGb):
    out = []
    for toolId in mathsTools:
        if toolId in onDemandTools:
            continue
        if toolId in heavyTools and 0 < memoryGb < smallComputerGb:
            continue
        out.append(toolId)
    return out
