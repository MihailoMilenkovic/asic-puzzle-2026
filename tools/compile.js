// Compiles a .ksy file to a Python parser module.
// The kaitai-struct-compiler npm package is a library with no CLI,
// so this script calls it directly.
// Usage: node compile.js <file.ksy> <out_dir>
const KaitaiStructCompiler = require("kaitai-struct-compiler");
const yaml = require("js-yaml");
const fs = require("fs");
const path = require("path");

const [src, outDir] = process.argv.slice(2);
if (!src || !outDir) {
  console.error("usage: node compile.js <file.ksy> <out_dir>");
  process.exit(2);
}

new KaitaiStructCompiler()
  .compile("python", yaml.load(fs.readFileSync(src, "utf8")), null, false)
  .then((files) => {
    for (const [name, code] of Object.entries(files)) {
      fs.writeFileSync(path.join(outDir, name), code);
      console.log("wrote", path.join(outDir, name));
    }
  })
  .catch((err) => {
    console.error(err);
    process.exit(1);
  });
