#!/usr/bin/env node
/* Check one filled recipe with the real kit (fillRecipe + compile layout checks). Used by the backend
   (orchestrator/recipes.py node_check) when Node is installed. Reads {"recipe", "slots"} on stdin, prints
   {"issues": [...]} on stdout; exit 1 when there are issues. No network, no files written. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { fillRecipe } from '../src/kit/recipes.js';
import { compile } from '../src/kit/diagram.js';
import { enrichSpec } from '../src/kit/art.js';

const KIT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'src', 'kit');
let input = '';
for await (const chunk of process.stdin) { input += chunk; if (input.length > 200000) break; }
let out;
try {
  const { recipe, slots } = JSON.parse(input);
  const r = fillRecipe(String(recipe), slots);
  const issues = r.issues.slice();
  if (r.spec) {
    const lib = { flat: JSON.parse(fs.readFileSync(path.join(KIT, 'assets', 'art-flat.json'), 'utf8')).art, '3d': JSON.parse(fs.readFileSync(path.join(KIT, 'assets', 'art-3d.json'), 'utf8')).art };
    const sp = JSON.parse(JSON.stringify(r.spec));
    issues.push(...enrichSpec(sp, lib), ...compile(sp).issues);
  }
  out = { issues: [...new Set(issues)], says: r.says || [] };
} catch (e) { out = { issues: ['could not check: ' + String(e && e.message || e).slice(0, 100)] }; }
process.stdout.write(JSON.stringify(out));
process.exit(out.issues.length ? 1 : 0);
