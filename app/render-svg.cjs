const path = require('path');
const bundled = path.join(__dirname,'..','runtime','node','node_modules','sharp');
const sharp = require(require('fs').existsSync(bundled) ? bundled : path.join(process.env.USERPROFILE || process.env.HOME,'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp'));
sharp(process.argv[2],{limitInputPixels:40000000}).resize({width:2048,height:2048,fit:'inside',withoutEnlargement:true}).png().toFile(process.argv[3]).catch(()=>process.exit(1));
