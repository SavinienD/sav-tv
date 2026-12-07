// Vérifie que les JS du lanceur (et adaptateurs) sont en ES5 pur (Tizen 3 / Chrome 47 / webOS 3).
// Usage : node tests/es5_check.js [fichiers...]   (acorn embarqué : tests/vendor/acorn, aucun npm install)
const fs = require('fs'), path = require('path');
const acorn = require(path.join(__dirname, 'vendor', 'acorn', 'acorn.js'));
const root = path.join(__dirname, '..', 'savtv_tvsetup');
let files = process.argv.slice(2);
if (!files.length) {
  const walk = d => fs.readdirSync(d, { withFileTypes: true }).flatMap(e => e.isDirectory() ? (e.name === '__pycache__' ? [] : walk(path.join(d, e.name))) : [path.join(d, e.name)]);
  files = walk(root).filter(f => f.endsWith('.js'));
}
let ko = 0;
for (const f of files) {
  try { acorn.parse(fs.readFileSync(f, 'utf8'), { ecmaVersion: 5 }); console.log('ES5 OK', path.relative(root, f)); }
  catch (e) { ko++; console.log('ES5 KO', path.relative(root, f), e.message); }
}
process.exit(ko ? 1 : 0);
