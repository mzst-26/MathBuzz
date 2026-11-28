#checks python files against docs/CODE_STYLE.md
import ast
import io
import os
import re
import sys
import tokenize

#the longest line allowed
maxLineLength = 120
#the most lines a file may have
maxFileLines = 500
#a comment line with this text exempts the line directly below it
exceptionMarker = "#rule 0:"
#a comment line with this text starts a block of old names kept until the cleanup pass
compatMarker = "#compat until the cleanup pass"
#the rule names, in the order they are printed
ruleNames = (
    "camel-case",
    "type-hint",
    "comprehension",
    "lambda",
    "dataclass",
    "docstring",
    "eol-comment",
    "comment-space",
    "comment-plain",
    "one-statement",
    "long-line",
    "file-length",
    "parse-error",
    "read-error",
)
#folders that are never walked
skipDirs = (".venv", "__pycache__", "node_modules", ".git", "dist", "build")
camelPattern = re.compile(r"^[a-z][a-zA-Z0-9]*$")
pascalPattern = re.compile(r"^[A-Z][a-zA-Z0-9]*$")
dunderPattern = re.compile(r"^__[a-zA-Z0-9]+__$")
bulletPattern = re.compile(r"^[-*+•]( |$)")
bannerPattern = re.compile(r"^[-=#*_~+/]{3,}")
arrowMarks = ("->", "=>", "<-", "→", "←", "⇒", "⇐")


#return a problem text when a name is not camelCase, else None
def nameProblem(name):
    #dunder names belong to python
    if dunderPattern.match(name):
        return None
    #short names and lone underscores are allowed
    stripped = name.lstrip("_")
    if len(stripped) <= 1:
        return None
    if camelPattern.match(stripped):
        return None
    return f"name {name} is not camelCase"


#return a problem text when a class name is not PascalCase, else None
def classNameProblem(name):
    if pascalPattern.match(name):
        return None
    return f"class name {name} is not PascalCase"


#turn one name check into a list of found items
def nameFound(line, name):
    problem = nameProblem(name)
    if problem is None:
        return []
    return [(line, "camel-case", problem)]


#list every argument object of a function definition
def allArguments(args):
    items = []
    items.extend(args.posonlyargs)
    items.extend(args.args)
    if args.vararg is not None:
        items.append(args.vararg)
    items.extend(args.kwonlyargs)
    if args.kwarg is not None:
        items.append(args.kwarg)
    return items


#check a function name, its return type and its argument names and types
def functionProblems(node):
    found = nameFound(node.lineno, node.name)
    if node.returns is not None:
        found.append((node.lineno, "type-hint", "return type hint used"))
    for arg in allArguments(node.args):
        if arg.annotation is not None:
            found.append((arg.lineno, "type-hint", f"argument {arg.arg} has a type hint"))
        if arg.arg not in ("self", "cls"):
            found.extend(nameFound(arg.lineno, arg.arg))
    return found


#return true when a decorator is the dataclass decorator
def isDataclassName(expression):
    if isinstance(expression, ast.Call):
        expression = expression.func
    if isinstance(expression, ast.Name):
        return expression.id == "dataclass"
    if isinstance(expression, ast.Attribute):
        return expression.attr == "dataclass"
    return False


#check a class name and its decorators
def classProblems(node):
    found = []
    problem = classNameProblem(node.name)
    if problem is not None:
        found.append((node.lineno, "camel-case", problem))
    for decorator in node.decorator_list:
        if isDataclassName(decorator):
            found.append((decorator.lineno, "dataclass", "dataclass used, write a plain class"))
    return found


#check an import line for the dataclasses module
def importProblems(node):
    names = []
    if isinstance(node, ast.ImportFrom):
        names.append(node.module or "")
    else:
        for alias in node.names:
            names.append(alias.name)
    found = []
    for name in names:
        if name == "dataclasses" or name.startswith("dataclasses."):
            found.append((node.lineno, "dataclass", "dataclasses imported, write a plain class"))
    return found


#check the first statement of a module, class or function for a docstring
def docstringProblems(node):
    if len(node.body) == 0:
        return []
    first = node.body[0]
    if not isinstance(first, ast.Expr):
        return []
    if not isinstance(first.value, ast.Constant):
        return []
    if not isinstance(first.value.value, str):
        return []
    return [(first.lineno, "docstring", "docstring used, put a #comment above the def instead")]


#look at every node of the tree and collect the rules that work on one node
def treeProblems(tree):
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            found.extend(docstringProblems(node))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found.extend(functionProblems(node))
        elif isinstance(node, ast.ClassDef):
            found.extend(classProblems(node))
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            found.extend(nameFound(node.lineno, node.id))
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
            found.extend(nameFound(node.lineno, node.attr))
        elif isinstance(node, ast.ExceptHandler) and node.name:
            found.extend(nameFound(node.lineno, node.name))
        elif isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            found.append((node.lineno, "comprehension", "comprehension used, write a for loop"))
        elif isinstance(node, ast.Lambda):
            found.append((node.lineno, "lambda", "lambda used, write a def"))
        elif isinstance(node, ast.AnnAssign):
            found.append((node.lineno, "type-hint", "variable type hint used"))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            found.extend(importProblems(node))
    return found


#find blocks where two statements share a line or a block starts on its header line
def statementProblems(tree):
    found = []
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            block = getattr(node, field, None)
            if not isinstance(block, list):
                continue
            previous = None
            for child in block:
                if not isinstance(child, ast.stmt):
                    continue
                #a block that starts on its header line is a one-liner
                if isinstance(node, ast.stmt) and child.lineno == node.lineno:
                    found.append((child.lineno, "one-statement", "more than one statement on this line"))
                if previous is not None and child.lineno <= previous.end_lineno:
                    found.append((child.lineno, "one-statement", "more than one statement on this line"))
                previous = child
    return found


#return the plain text problems of one comment body
def plainProblems(text):
    problems = []
    if bulletPattern.match(text):
        problems.append("comment starts with a bullet")
    for mark in arrowMarks:
        if mark in text:
            problems.append("comment has an arrow")
            break
    if "===" in text or bannerPattern.match(text):
        problems.append("comment is a banner")
    if "'" in text or "’" in text:
        problems.append("comment has an apostrophe")
    return problems


#check one comment token for placement, spacing and plain text
def commentFound(tok):
    found = []
    line = tok.start[0]
    body = tok.string[1:]
    #a shebang line on the first line is allowed
    if line == 1 and tok.string.startswith("#!"):
        return found
    codeBefore = tok.line[:tok.start[1]].strip()
    if codeBefore != "":
        found.append((line, "eol-comment", "comment at the end of a line of code, put it above"))
    if body[:1] == " ":
        found.append((line, "comment-space", "space after # (write #comment)"))
    #a rule 0 note is free text
    if body.startswith("rule 0:"):
        return found
    for problem in plainProblems(body.strip()):
        found.append((line, "comment-plain", problem))
    return found


#check comments and semicolons, which need the tokens and not the tree
def tokenProblems(text):
    found = []
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError):
        return found
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            found.extend(commentFound(tok))
        elif tok.type == tokenize.OP and tok.string == ";":
            found.append((tok.start[0], "one-statement", "more than one statement on this line"))
    return found


#check line length and file length
def lineProblems(lines):
    found = []
    number = 0
    for text in lines:
        number += 1
        if len(text) > maxLineLength:
            found.append((number, "long-line", f"line has {len(text)} characters, the limit is {maxLineLength}"))
    if len(lines) > maxFileLines:
        found.append((maxFileLines + 1, "file-length", f"file has {len(lines)} lines, the limit is {maxFileLines}"))
    return found


#find the lines that a rule 0 comment exempts
def exemptLines(lines):
    exempt = set()
    number = 0
    for text in lines:
        number += 1
        if text.strip().startswith(exceptionMarker):
            exempt.add(number + 1)
    return exempt


#list the lines where old names may stay, they only skip the camel case rule
def compatBlockLines(lines):
    kept = set()
    inside = False
    number = 0
    for text in lines:
        number += 1
        if text.strip().startswith(compatMarker):
            inside = True
            continue
        if text.strip() == "":
            inside = False
            continue
        if inside:
            kept.add(number)
    return kept


#a decorated def or class is exempt when the line above its first decorator is marked
def decoratedExemptions(tree, exempt):
    extra = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.decorator_list:
            firstLine = node.decorator_list[0].lineno
            if firstLine in exempt:
                extra.add(node.lineno)
    return exempt | extra


#check one source text and return a sorted list of (line, rule, message)
def checkSource(text):
    lines = text.splitlines()
    found = []
    tree = None
    #a syntax error stops the tree rules but the line rules still run
    try:
        tree = ast.parse(text)
    except SyntaxError as error:
        found.append((error.lineno or 1, "parse-error", f"cannot parse the file: {error.msg}"))
    exempt = exemptLines(lines)
    compat = compatBlockLines(lines)
    if tree is not None:
        exempt = decoratedExemptions(tree, exempt)
        found.extend(treeProblems(tree))
        found.extend(statementProblems(tree))
    found.extend(tokenProblems(text))
    found.extend(lineProblems(lines))
    kept = []
    for item in found:
        if item[0] in exempt:
            continue
        if item[0] in compat and item[1] == "camel-case":
            continue
        if item in kept:
            continue
        kept.append(item)
    kept.sort()
    return kept


#read one file and check it
def checkFile(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError) as error:
        return [(1, "read-error", f"cannot read the file: {error}")]
    return checkSource(text)


#walk the folders given and list the python files, explicit files are always kept
def collectFiles(paths):
    seen = {}
    for path in paths:
        if os.path.isdir(path):
            for root, dirs, names in os.walk(path):
                keep = []
                for d in dirs:
                    if d not in skipDirs:
                        keep.append(d)
                dirs[:] = keep
                for name in sorted(names):
                    if name.endswith(".py"):
                        full = os.path.normpath(os.path.join(root, name))
                        seen[full] = True
        else:
            seen[os.path.normpath(path)] = True
    return sorted(seen)


#count the violations in a results dict
def violationCount(results):
    total = 0
    for path in results:
        total += len(results[path])
    return total


#make the text of rule counts for one list of violations
def ruleCountText(items):
    counts = {}
    for item in items:
        counts[item[1]] = counts.get(item[1], 0) + 1
    parts = []
    for rule in sorted(counts):
        parts.append(f"{rule}={counts[rule]}")
    return ", ".join(parts)


#build the summary text with counts per rule and per file
def summaryText(results):
    ruleTotals = {}
    fileRows = []
    for path in sorted(results):
        items = results[path]
        if len(items) > 0:
            fileRows.append((len(items), path, ruleCountText(items)))
        for item in items:
            ruleTotals[item[1]] = ruleTotals.get(item[1], 0) + 1
    lines = []
    lines.append(f"files checked: {len(results)}")
    lines.append(f"violations: {violationCount(results)}")
    lines.append("per rule:")
    for rule in ruleNames:
        lines.append(f"  {rule}: {ruleTotals.get(rule, 0)}")
    lines.append("per file (most first):")
    for count, path, detail in sorted(fileRows, reverse=True):
        lines.append(f"  {count}  {path}  [{detail}]")
    return "\n".join(lines)


#print every violation as path, line, rule and message
def printViolations(results):
    for path in sorted(results):
        for line, rule, message in results[path]:
            print(f"{path}:{line}: [{rule}] {message}")
    print(f"{violationCount(results)} violation(s) in {len(results)} file(s) checked")


#the default folder is the backend
def defaultPath():
    toolsFolder = os.path.dirname(os.path.abspath(__file__))
    repoRoot = os.path.dirname(toolsFolder)
    return os.path.join(repoRoot, "backend")


#run the checker from the command line
def main(argv):
    showSummary = False
    paths = []
    for arg in argv:
        if arg == "--summary":
            showSummary = True
        else:
            paths.append(arg)
    if len(paths) == 0:
        paths = [defaultPath()]
    results = {}
    for path in collectFiles(paths):
        results[path] = checkFile(path)
    if showSummary:
        print(summaryText(results))
    else:
        printViolations(results)
    if violationCount(results) > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
