#!/usr/bin/env node
/* Writes a version into the script addresses of site/play/index.html (engine.js?v=...).
 *
 *     node scripts/stamp_play_files.js
 *
 * Browsers keep a script for hours. Without a version, a new page runs with an old engine.js and shows no map.
 * Run it again after engine.js, view.js, worker.js or domi.js changes. tests/test_play_view.js fails until then.
 */
'use strict';
const fs = require('fs'), path = require('path'), crypto = require('crypto');
const play = path.join(__dirname, '..', 'site', 'play'), page = path.join(play, 'index.html');

function version() {
  const hash = crypto.createHash('sha256');
  for (const name of ['engine.js', 'view.js', 'worker.js', 'domi.js']) hash.update(fs.readFileSync(path.join(play, name), 'utf8').replace(/\r\n/g, '\n'));
  return hash.digest('hex').slice(0, 10);
}
const stamped = html => html.replace(/(<script src="(?:engine|view|domi)\.js)(?:\?v=\w*)?"/g, '$1?v=' + version() + '"');

module.exports = { page, stamped };
if (require.main === module) {
  fs.writeFileSync(page, stamped(fs.readFileSync(page, 'utf8')));
  console.log('version', version());
}
