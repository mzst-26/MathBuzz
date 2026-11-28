//the checks scripts/check_layout.py runs inside the page; returns a list of findings
() => {
  const found = [];
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) {
      return null;
    }
    let e = el;
    while (e && e !== document.body) {
      const cs = getComputedStyle(e);
      const hidden = cs.display === 'none' || cs.visibility === 'hidden';
      if (hidden || parseFloat(cs.opacity) < 0.05) {
        return null;
      }
      e = e.parentElement;
    }
    return r;
  };
  const area = (a, b) => {
    const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return (x > 1.5 && y > 1.5) ? x * y : 0;
  };
  const inside = (outer, inner, tol) => {
    const inX = inner.left >= outer.left - tol && inner.right <= outer.right + tol;
    const inY = inner.top >= outer.top - tol && inner.bottom <= outer.bottom + tol;
    return inX && inY;
  };
  const words = (el) => (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40);
  const box = (r) => [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)];

  //text against text, shapes, icons and the edge of its figure
  const checkFigure = (item, name) => {
    const texts = [];
    item.querySelectorAll('svg text, .vlab, .vpill').forEach((t) => {
      if (t.closest('defs, marker, clipPath, .vprobe')) {
        return;
      }
      const r = visible(t);
      if (r && words(t)) {
        texts.push({ r, s: words(t), el: t });
      }
    });
    const frameBox = item.getBoundingClientRect();
    const shapes = [];
    item.querySelectorAll('svg rect, svg circle, svg ellipse, svg polygon').forEach((s) => {
      if (s.closest('defs, marker, clipPath, .anim')) {
        return;
      }
      const r = visible(s);
      if (!r || (r.width >= frameBox.width * 0.9 && r.height >= frameBox.height * 0.9)) {
        return;
      }
      shapes.push({ r, tag: s.tagName });
    });
    const icons = [];
    item.querySelectorAll('svg g[data-i] > g[stroke-linecap]').forEach((g) => {
      const r = visible(g.parentElement);
      if (r) {
        icons.push({ r });
      }
    });
    for (let i = 0; i < texts.length; i++) {
      const t = texts[i];
      for (let j = i + 1; j < texts.length; j++) {
        const a = area(t.r, texts[j].r);
        if (a > 4) {
          found.push({ check: 'text on text', where: name, a: t.s, b: texts[j].s, area: Math.round(a) });
        }
      }
      for (const s of shapes) {
        const a = area(t.r, s.r);
        if (a > 4 && !inside(s.r, t.r, 1)) {
          found.push({ check: 'text across a shape edge', where: name, text: t.s, shape: s.tag, textBox: box(t.r), shapeBox: box(s.r) });
        }
      }
      for (const ic of icons) {
        const a = area(t.r, ic.r);
        if (a > 4) {
          found.push({ check: 'text on an icon', where: name, text: t.s, area: Math.round(a) });
        }
      }
      const svg = t.el.closest('svg');
      const isSvgText = t.el.tagName.toLowerCase() === 'text';
      const holder = isSvgText && svg ? svg : (t.el.closest('.vcanvas') || item);
      const frame = holder.getBoundingClientRect();
      if (!inside(frame, t.r, 1)) {
        found.push({ check: 'text outside its figure', where: name, text: t.s, textBox: box(t.r), frame: box(frame) });
      }
    }
  };

  //code panels: wrapped code fits, scrolling code shows a cue, never one huge line
  const checkCode = (item, name) => {
    item.querySelectorAll('.code pre').forEach((pre) => {
      if (!visible(pre)) {
        return;
      }
      const over = pre.scrollWidth - pre.clientWidth;
      const wraps = pre.classList.contains('wrap');
      if (wraps && over > 1) {
        found.push({ check: 'wrapped code still wider than its panel', where: name, px: over });
      }
      const cue = pre.closest('.cscroll');
      const cued = cue && /r/.test(cue.getAttribute('data-ovf') || '');
      if (!wraps && over > 1 && pre.scrollLeft < 1 && !cued) {
        found.push({ check: 'code cut at the edge with no scroll cue', where: name });
      }
      const code = pre.querySelector('code');
      if (code && over > 1 && code.getBoundingClientRect().width <= pre.clientWidth) {
        found.push({ check: 'code panel overflows by its own padding', where: name, px: over });
      }
      const lines = pre.querySelectorAll('.cl');
      if (lines.length === 1 && (lines[0].textContent || '').length > 100) {
        found.push({ check: 'code shown as one long line', where: name });
      }
    });
  };

  //exercise editor: both layers wrap the same way, and a scrolling editor shows a cue
  const checkEditor = (item, name) => {
    item.querySelectorAll('.ed').forEach((ed) => {
      const ta = ed.querySelector('textarea');
      const hl = ed.querySelector('.ed-hl');
      if (!ta || !hl || !visible(ta)) {
        return;
      }
      const sideways = ta.scrollWidth > ta.clientWidth + 1;
      if (ed.classList.contains('wrap')) {
        if (sideways) {
          found.push({ check: 'editor wraps but still scrolls sideways', where: name });
        }
        if (Math.abs(ta.scrollHeight - hl.scrollHeight) > 3) {
          found.push({ check: 'editor layers wrap differently', where: name, textarea: ta.scrollHeight, highlight: hl.scrollHeight });
        }
        return;
      }
      const cue = ed.querySelector('.ed-area').getAttribute('data-ovf') || '';
      if (sideways && !/r/.test(cue)) {
        found.push({ check: 'editor cut at the edge with no scroll cue', where: name });
      }
    });
  };

  document.querySelectorAll('[data-check], .vis, .scene-view').forEach((item) => {
    if (item.closest('[data-check]') && !item.matches('[data-check]')) {
      return;
    }
    const name = item.getAttribute('data-check') || item.getAttribute('data-kind') || 'figure';
    checkFigure(item, name);
    checkCode(item, name);
    checkEditor(item, name);
  });
  const pageOver = document.documentElement.scrollWidth - window.innerWidth;
  if (pageOver > 1) {
    found.push({ check: 'page wider than the window', px: pageOver });
  }
  return found;
}
