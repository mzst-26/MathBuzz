//display side clean up of generated code: code stored with literal backslash n escapes and several statements on one
//long line is shown as real lines; highlighted line numbers are mapped to the new lines
import { normaliseLang } from "./highlight";

interface LangRules {
  comment: string;
  quotes: string[];
  //backslash escapes inside strings
  escapes: boolean;
  //matlab: a quote after a name or bracket is the transpose operator, not a string
  matlabQuote: boolean;
  //keep the semicolon at the end of each split statement (matlab prints the value without it)
  keepSemi: boolean;
}

const langRules: Record<string, LangRules> = {
  matlab: { comment: "%", quotes: ['"', "'"], escapes: false, matlabQuote: true, keepSemi: true },
  python: { comment: "#", quotes: ['"', "'"], escapes: true, matlabQuote: false, keepSemi: false },
  javascript: { comment: "//", quotes: ['"', "'", "`"], escapes: true, matlabQuote: false, keepSemi: true },
  typescript: { comment: "//", quotes: ['"', "'", "`"], escapes: true, matlabQuote: false, keepSemi: true },
  r: { comment: "#", quotes: ['"', "'"], escapes: true, matlabQuote: false, keepSemi: false },
};

const openers = "([{";
const closers = ")]}";

//true when a quote at i starts a string (matlab transpose rule otherwise always)
function startsString(line: string, i: number, rules: LangRules): boolean {
  const ch = line[i];
  if (!rules.quotes.includes(ch)) {
    return false;
  }
  if (!rules.matlabQuote || ch !== "'") {
    return true;
  }
  const prev = i > 0 ? line[i - 1] : " ";
  return /[\s(\[{,;=:+\-*/<>&|~!^]/.test(prev);
}

//index just after the string that starts at i
function skipString(line: string, i: number, rules: LangRules): number {
  const q = line[i];
  let j = i + 1;
  while (j < line.length) {
    if (rules.escapes && line[j] === "\\") {
      j += 2;
      continue;
    }
    if (line[j] === q) {
      if (rules.matlabQuote && line[j + 1] === q) {
        j += 2;
        continue;
      }
      return j + 1;
    }
    j += 1;
  }
  return j;
}

//code with no real line breaks but literal backslash n (or t) outside its strings was stored escaped: turn the
//escapes into real breaks and tabs; escapes inside string literals stay as they are
export function unescapeFlat(code: string, lang?: string): string {
  if (code.includes("\n") || !/\\[nt]/.test(code)) {
    return code;
  }
  const rules = langRules[normaliseLang(lang)] ?? langRules.python;
  let out = "";
  let changed = false;
  let inComment = false;
  let i = 0;
  while (i < code.length) {
    if (code.startsWith("\\r\\n", i)) {
      out += "\n";
      changed = true;
      inComment = false;
      i += 4;
      continue;
    }
    if (code.startsWith("\\n", i)) {
      out += "\n";
      changed = true;
      inComment = false;
      i += 2;
      continue;
    }
    if (inComment) {
      out += code[i];
      i += 1;
      continue;
    }
    if (code.startsWith("\\t", i)) {
      out += "\t";
      changed = true;
      i += 2;
      continue;
    }
    if (code.startsWith(rules.comment, i)) {
      inComment = true;
      out += code[i];
      i += 1;
      continue;
    }
    if (startsString(code, i, rules)) {
      //a string ends at its closing quote or at an escaped line break, whichever comes first
      const end = skipString(code, i, rules);
      const piece = code.slice(i, end);
      out += piece;
      i = end;
      continue;
    }
    out += code[i];
    i += 1;
  }
  return changed ? out : code;
}

const pyCompound = /^(if|elif|else|for|while|def|class|with|try|except|finally|async|match|case|lambda)\b/;
const mOpen = /^(for|parfor|while|if|switch|function|try)\b/;
const mMiddle = /^(else|elseif|case|otherwise|catch)\b/;
const mEnd = /^end\b/;
const mHeader = /^(for|parfor|while|if|elseif|switch)\b/;

//split one long line at its top level statement separators (not inside brackets, strings or a comment)
export function splitStatements(line: string, lang?: string, maxLen = 80): string[] {
  const id = normaliseLang(lang);
  const rules = langRules[id];
  if (!rules || line.length <= maxLen) {
    return [line];
  }
  const indent = /^\s*/.exec(line)![0];
  const body = line.slice(indent.length);
  if (id === "python" && pyCompound.test(body)) {
    return [line];
  }
  const pieces: string[] = [];
  let depth = 0;
  let start = 0;
  let i = 0;
  let comment = "";
  while (i < body.length) {
    const ch = body[i];
    if (body.startsWith(rules.comment, i)) {
      comment = body.slice(i).trim();
      break;
    }
    if (startsString(body, i, rules)) {
      i = skipString(body, i, rules);
      continue;
    }
    if (openers.includes(ch)) {
      depth += 1;
    } else if (closers.includes(ch)) {
      depth = Math.max(0, depth - 1);
    } else if (depth === 0 && ch === ";") {
      const piece = body.slice(start, rules.keepSemi ? i + 1 : i).trim();
      pieces.push(piece);
      start = i + 1;
    } else if (depth === 0 && ch === "," && id === "matlab" && mHeader.test(body.slice(start).trim())) {
      //a matlab block header ends at its first top level comma (for k = 1:10, ...)
      pieces.push(body.slice(start, i).trim());
      start = i + 1;
    }
    i += 1;
  }
  const rest = body.slice(start, comment ? body.length - comment.length : body.length).trim();
  if (rest) {
    pieces.push(rest);
  }
  const kept = pieces.filter((p) => p && p !== ";");
  if (comment) {
    if (kept.length) {
      kept[kept.length - 1] = `${kept[kept.length - 1]} ${comment}`;
    } else {
      kept.push(comment);
    }
  }
  if (kept.length < 2) {
    return [line];
  }
  if (id !== "matlab") {
    return kept.map((p) => indent + p);
  }
  //matlab blocks opened and closed on this line are indented four spaces per level
  const out: string[] = [];
  let level = 0;
  for (const p of kept) {
    if (mEnd.test(p) || mMiddle.test(p)) {
      level = Math.max(0, level - 1);
    }
    out.push(indent + "    ".repeat(level) + p);
    if (mOpen.test(p) || mMiddle.test(p)) {
      level += 1;
    }
  }
  return out;
}

export interface DisplayCode {
  code: string;
  //for every line of the unescaped code, the line numbers it became (1 based)
  map: number[][];
  baseCount: number;
  lineCount: number;
  changed: boolean;
}

//the code as it should be shown, with a map from the stored line numbers to the shown ones
export function displayCode(code: string, lang?: string): DisplayCode {
  const raw = String(code ?? "").replace(/\r\n?/g, "\n");
  const flat = unescapeFlat(raw, lang);
  const lines = flat.split("\n");
  const out: string[] = [];
  const map: number[][] = [];
  for (const line of lines) {
    const parts = splitStatements(line, lang);
    const nums: number[] = [];
    for (const p of parts) {
      out.push(p);
      nums.push(out.length);
    }
    map.push(nums);
  }
  const shown = out.join("\n");
  return { code: shown, map, baseCount: lines.length, lineCount: out.length, changed: shown !== raw };
}

//highlighted line numbers in the shown code; numbers past the stored line count were written for the split code
//already (the model meant one statement per line), so they are kept as they are
export function remapLines(lines: Iterable<number>, d: DisplayCode): number[] {
  const list = [...lines];
  const set = new Set<number>();
  const pastEnd = list.some((n) => n > d.baseCount);
  for (const n of list) {
    if (pastEnd) {
      if (n >= 1 && n <= d.lineCount) {
        set.add(n);
      }
      continue;
    }
    for (const m of d.map[n - 1] ?? []) {
      set.add(m);
    }
  }
  return [...set].sort((a, b) => a - b);
}
