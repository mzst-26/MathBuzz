// @ts-nocheck
/* Ported from the Study Hub (site/assets/js/video/diagram.js) into MathBuzz's kit. Same layout code, now a
   browser ES module (no UMD, no require): pure functions, no DOM, no network, no eval / new Function.
   Changes from the original: ES module wrapper; icons imported from ./icons.js; lines marked "MathBuzz:" (label spacing
   fixes from docs/research/DEFECTS.md). Everything else is verbatim so the two projects lay scenes out alike. */
//The code now lives in ./diagram/ (core, kinds-boxes, kinds-grids, kinds-maths, render, schemas), split by
//responsibility to keep each file short; this file keeps the public API in one place.
import { ICON_NAMES, KINDS, W, H, LIGHT, DARK, esc, fmt, parseNum, tw, wrap } from './diagram/core.js';
import { compileFn, evalExpr, showOps } from './diagram/kinds-grids.js';
import { compile, frame, svg, view3d, artNodes } from './diagram/render.js';
import { schema, SCHEMAS, GUIDE } from './diagram/schemas.js';

export const api = { compileFn, view3d, artNodes, ICON_NAMES, KINDS, compile, svg, frame, schema, SCHEMAS, GUIDE, evalExpr, parseNum, fmt, tw, wrap, W, H, LIGHT, DARK };
export { compileFn, view3d, artNodes, ICON_NAMES, KINDS, compile, svg, frame, schema, SCHEMAS, GUIDE, evalExpr, parseNum, fmt, tw, wrap, W, H, LIGHT, DARK, esc, showOps };
export default api;
