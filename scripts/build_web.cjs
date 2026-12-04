const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const output = path.join(root, 'public');
fs.mkdirSync(output, {recursive: true});
for (const filename of ['index.html', 'app.css', 'app.js', 'favicon.svg']) {
  fs.copyFileSync(path.join(root, 'web', filename), path.join(output, filename));
}
console.log('Built public/ from web/. No dependencies required.');
