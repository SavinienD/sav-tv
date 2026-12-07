// Vérifie que les JS du lanceur (et adaptateurs) sont en ES5 pur (Tizen 3 / Chrome 47 / webOS 3).
// Usage : node tests/es5_check.js [fichiers...]   (acorn : NODE_PATH=%TEMP%\node_modules ou npm global)
const fs = require('fs'), path = require('path');
let acorn; try { acorn = require('acorn'); } catch (e) { acorn = require(path.join(process.env.APPDATA, 'npm', 'node_modules', 'acorn')); }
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
