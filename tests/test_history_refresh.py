"""Run the production desktop history refresh flow with controlled API replies."""
import subprocess,unittest
from app.registry import NODE,ROOT

HARNESS=r"""
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const controls=new Map();
function element(){return {value:'',textContent:'',hidden:false,disabled:false,dataset:{},children:[],listeners:{},classList:{add(){},remove(){},toggle(){}},addEventListener(name,handler){this.listeners[name]=handler},setAttribute(){},replaceChildren(...nodes){this.children=[...nodes]},append(...nodes){this.children.push(...nodes)},querySelector(){return null},close(){}}}
const context={console,JSON,setInterval(){},window:{addEventListener(){}},document:{hidden:false,createElement:element,addEventListener(){},querySelectorAll:()=>[],querySelector(id){if(!controls.has(id))controls.set(id,element());return controls.get(id)}},toast(){},draws:0,rendered:[],calls:0};
context.api=async()=>[];vm.createContext(context);
vm.runInContext(fs.readFileSync('public/desktop-ui.js','utf8'),context);
vm.runInContext('renderArchive=function(){draws++;rendered=archiveEntries.map(item=>item.id)}',context);
const control=id=>context.document.querySelector(id);
const tick=()=>new Promise(resolve=>setImmediate(resolve));
async function test(){
"""

class HistoryRefreshTests(unittest.TestCase):
 def run_js(self,code):
  result=subprocess.run([NODE,'-e',HARNESS+code+'\n}\ntest().catch(e=>{console.error(e);process.exitCode=1});'],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
  self.assertEqual(result.returncode,0,result.stderr)
 def test_filtered_result_opens_its_original_saved_path_index(self):
  self.run_js("""
const source=fs.readFileSync('public/desktop-ui.js','utf8');
vm.runInContext(source.slice(source.indexOf('function visibleArchiveEntries()'),source.indexOf("document.querySelector('#archiveViewBtn').addEventListener")),context);
const actions=[],opened=[];context.node=()=>element();context.action=(label,handler)=>{actions.push(handler);return element()};
context.window.pywebview={api:{open_history_result:async(id,index)=>{opened.push([id,index]);return {ok:true}}}};
vm.runInContext("archiveEntries=[{id:'batch',format:'jpg',label:'PNG to JPG',completed:1,inputNames:['source.png'],savedPaths:['C:/results/second.jpg'],savedPathIndices:[1],displayResults:[{name:'first.jpg',path:null,index:0},{name:'second.jpg',path:'C:/results/second.jpg',index:1}],results:[]}]",context);
context.renderArchive();await actions[0]();assert.deepEqual(opened,[['batch',1]]);
""")
 def test_manual_refresh_reloads_and_reports_success_without_clearing_search(self):
  self.run_js("""
control('#historySearch').value='photo';let resolve;
context.api=()=>new Promise(done=>resolve=done);
const pending=context.refreshArchive(true);
assert.equal(control('#refreshArchive').disabled,true);assert.match(control('#historyStatus').textContent,/جارٍ/);
resolve([{id:'new'}]);await pending;
assert.deepEqual(Array.from(context.rendered),['new']);assert.equal(control('#historyStatus').textContent,'تم تحديث السجل.');
assert.equal(control('#refreshArchive').disabled,false);assert.equal(control('#historySearch').value,'photo');
""")
 def test_selection_survives_refresh_and_select_all_follows_the_search(self):
  self.run_js("""
const source=fs.readFileSync('public/desktop-ui.js','utf8');
vm.runInContext(source.slice(source.indexOf('function visibleArchiveEntries()'),source.indexOf("document.querySelector('#archiveViewBtn').addEventListener")),context);
context.node=()=>element();context.action=()=>element();
vm.runInContext("archiveEntries=[{id:'first',label:'PNG to JPG',results:[{name:'first.jpg'}],displayResults:[]},{id:'second',label:'PNG to JPG',results:[{name:'second.jpg'}],displayResults:[]}]",context);
control('#selectArchive').listeners.click();
const check=control('#archiveList').children[0].children[0].children[0].children[0];check.checked=true;check.listeners.change();
assert.equal(control('#deleteSelectedArchive').disabled,false);
context.api=async()=>[{id:'first',results:[{name:'first.jpg'}]},{id:'second',results:[{name:'second.jpg'}]},{id:'third',results:[]}];await context.refreshArchive();
assert.equal(vm.runInContext("archiveSelection.has('first')",context),true);
control('#historySearch').value='second';control('#selectAllArchive').listeners.change({target:{checked:true}});
assert.equal(vm.runInContext('archiveSelection.size',context),2);assert.equal(vm.runInContext("archiveSelection.has('third')",context),false);
""")
 def test_selected_delete_only_posts_after_confirmation_and_keeps_other_records(self):
  self.run_js("""
let dialog;const requests=[];context.node=()=>element();context.action=(text,handler)=>({...element(),handler});context.openDialog=(title,body)=>dialog=body;
vm.runInContext("archiveEntries=[{id:'first'},{id:'second'}];archiveSelection.add('first')",context);
context.api=async(url,body)=>{requests.push([url,body]);return url.endsWith('/delete')?{ok:true}:[{id:'second'}]};
context.confirmArchiveDelete(false);assert.equal(requests.length,0);
await dialog.children[1].children[0].handler();await tick();
assert.equal(requests[0][0],'/api/history/delete');assert.deepEqual(Array.from(requests[0][1].ids),['first']);assert.equal(requests[0][1].all,undefined);
assert.deepEqual(Array.from(context.rendered),['second']);assert.equal(vm.runInContext('archiveSelection.size',context),0);
""")
 def test_old_refresh_cannot_restore_records_after_delete_all(self):
  self.run_js("""
let dialog,resolve;context.node=()=>element();context.action=(text,handler)=>({...element(),handler});context.openDialog=(title,body)=>dialog=body;
vm.runInContext("archiveEntries=[{id:'old'}]",context);let reads=0;
context.api=async(url,body)=>url.endsWith('/delete')?{ok:true}:++reads===1?new Promise(done=>resolve=done):[];
const pending=context.refreshArchive();context.confirmArchiveDelete(true);await dialog.children[1].children[0].handler();
resolve([{id:'old'}]);await pending;await tick();assert.equal(vm.runInContext('archiveEntries.length',context),0);assert.deepEqual(Array.from(context.rendered),[]);
""")
 def test_overlapping_manual_requests_queue_one_fresh_read_after_pending_auto_read(self):
  self.run_js("""
context.api=async()=>[{id:'initial'}];await context.refreshArchive();
let resolve;context.api=()=>{context.calls++;return context.calls===1?new Promise(done=>resolve=done):Promise.resolve([{id:'latest'}])};
const pending=context.refreshArchive();await context.refreshArchive(true);await context.refreshArchive(true);
assert.equal(context.calls,1);resolve([{id:'older'}]);await pending;await tick();
assert.equal(context.calls,2);assert.deepEqual(Array.from(context.rendered),['latest']);
""")
 def test_failure_keeps_existing_history_and_retry_restores_status(self):
  self.run_js("""
context.api=async()=>[{id:'saved'}];await context.refreshArchive();
context.api=async()=>{throw new Error('تعذّر الاتصال')};await context.refreshArchive(true);
assert.deepEqual(Array.from(context.rendered),['saved']);assert.match(control('#historyStatus').textContent,/تعذّر/);assert.equal(control('#refreshArchive').disabled,false);
context.api=async()=>[{id:'recovered'}];await context.refreshArchive();
assert.deepEqual(Array.from(context.rendered),['recovered']);assert.equal(control('#historyStatus').textContent,'');
""")
 def test_automatic_refresh_only_when_visible_and_unchanged_data_does_not_repaint(self):
  self.run_js("""
context.api=async()=>{context.calls++;return [{id:'same'}]};
control('#archiveView').hidden=true;context.refreshVisibleArchive();assert.equal(context.calls,0);
control('#archiveView').hidden=false;context.document.hidden=true;context.refreshVisibleArchive();assert.equal(context.calls,0);
context.document.hidden=false;context.refreshVisibleArchive();await tick();assert.equal(context.calls,1);assert.equal(context.draws,1);
context.refreshVisibleArchive();await tick();assert.equal(context.calls,2);assert.equal(context.draws,1);
""")
