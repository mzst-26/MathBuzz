/* Test helper: read a text file of the web app (relative to web/), for tests that check source files such as CSS
   (vitest turns CSS imports into empty modules). */
import fs from 'node:fs';
export const readText = (rel) => fs.readFileSync(new URL('../' + rel, import.meta.url), 'utf8');
