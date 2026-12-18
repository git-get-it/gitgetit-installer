// Offline production build for a Windows host with Linux-only Vite native modules.
const fs = require('node:fs'), path = require('node:path')
const ts = require(process.env.TYPESCRIPT_JS||'typescript')
const root=path.resolve(__dirname,'../frontend')
const read = file => fs.readFileSync(path.join(root,file),'utf8')
const out = path.join(root,'dist')
fs.mkdirSync(out,{recursive:true})
const mods = new Map()
const vendor = {'react':'react/cjs/react.production.js','react/jsx-runtime':'react/cjs/react-jsx-runtime.production.js','react-dom':'react-dom/cjs/react-dom.production.js','react-dom/client':'react-dom/cjs/react-dom-client.production.js','scheduler':'scheduler/cjs/scheduler.production.js'}
function add(id) {
  if(mods.has(id)) return
  mods.set(id, '')
  let code
  if (vendor[id]) code = read('node_modules/'+vendor[id])
  else {
    const source = read(id)
    const result = ts.transpileModule(source,{fileName:id,reportDiagnostics:true,compilerOptions:{
      target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX,esModuleInterop:true,
    }})
    if(result.diagnostics.length) throw Error(result.diagnostics.map(x=>x.messageText).join(','))
    code = result.outputText
  }
  code=code.replace(/require\(["']([^"']+)["']\)/g,(_,name)=>{
    if(name.endsWith('.css')) return 'undefined'
    if(name.startsWith('.')) {
      name=path.posix.join(path.posix.dirname(id),name)
      if(!name.endsWith('.jsx')&&!name.endsWith('.js')) name+=fs.existsSync(path.join(root,name+'.jsx'))?'.jsx':'.js'
    }
    add(name)
    return 'require('+JSON.stringify(name)+')'
  })
  mods.set(id,code)
}
add('src/main.jsx')
const bundle = '(()=>{const modules={'+Array.from(mods,([id,c])=>JSON.stringify(id)+':function(module,exports,require){\n'+c+'\n}').join(',')+
  '};const cache={};function require(id){if(!cache[id]){const m=cache[id]={exports:{}};modules[id](m,m.exports,require)}return cache[id].exports} require("src/main.jsx")})();'
fs.writeFileSync(path.join(out,'ui.js'),bundle)
fs.writeFileSync(path.join(out,'ui.css'),read('src/index.css'))
fs.writeFileSync(path.join(out,'index.html'),read('index.html').replace('</head>','<link rel="stylesheet" href="./ui.css"></head>').replace('/src/main.jsx','./ui.js'))
for (const file of ['logo.png','login_bg.jpg']) fs.copyFileSync(path.join(root,'public',file),path.join(out,file))
console.log(mods.size, 'modules')
