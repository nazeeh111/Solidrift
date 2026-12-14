// Execute the real viewer against a small synthetic report to test failed-run
// authority. These DOM stubs test controls/labels, not rendering or mesh validity.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(path.join(__dirname,'../solidrift/web/app.js'),'utf8');
const mesh={name:'test',vertices:[[0,0,0],[1,0,0],[0,1,0],[0,0,1]],faces:[[0,2,1],[0,1,3],[0,3,2],[1,2,3]],ancestry:[0,1,2,3].map(i=>({cluster:[i],weights:{[i]:1}}))};
const report={schema_version:1,baseline:{operation:'UNION',inputs:{A:mesh,B:mesh},outputs:{FLOAT:mesh,MANIFOLD:mesh}},reduction:{original_operands:[mesh,mesh],operands:[mesh,mesh],accepted_steps:[],final_outputs:{FLOAT:mesh,MANIFOLD:mesh}},repair:{accepted:{patch:[0,1,2].map(vertex=>({vertex,before:mesh.vertices[vertex],after:mesh.vertices[vertex]})),witness_repaired:[mesh,mesh],full_repaired:[mesh,mesh],undo_inputs:[mesh,mesh],undo_signature:{geometry:mesh},full_check:{output_geometry:mesh,reference_geometry:mesh},intervention:{side:0,vertices:[0,1,2],delta:[0,0,0]},cluster:[0,1,2]}}};
function harness(r,fetch){
 let download;
 const ids={},buttons=['original','witness','repaired','undo'].map(s=>element(s)),workbench=element();
 function element(stage){return {tagName:stage?'BUTTON':'DIV',dataset:{stage},textContent:'',hidden:false,disabled:false,style:{},value:'0',checked:true,
  children:[],lastChild:{textContent:' Witness'},listeners:{},classList:{toggle(){}},setAttribute(){},replaceChildren(){this.children=[]},append(e){this.children.push(e)},
  focus(){},click(){this.listeners.click?.()},addEventListener(name,fn){this.listeners[name]=fn},getBoundingClientRect(){return {width:500,height:300,left:0,top:0}},
  getContext(){return new Proxy({},{get:()=>()=>{},set:()=>true})},setPointerCapture(){}}}
 function get(id){return ids[id]??=Object.assign(element(),{id});}
 get('solidrift-data').textContent=r===null?'__SOLIDRIFT_DATA__':JSON.stringify(r);
 // The workbench precedes the buttons in document order and gains the same
 // data-stage value as the active button. Model tag and attribute matching.
 const document={getElementById:get,querySelectorAll(selector){
  if(selector==='.workbench')return [workbench];
  const match=/^(button)?\[data-stage(?:="([^"]+)")?\]$/.exec(selector);
  assert.ok(match,`Unsupported test selector: ${selector}`);
  return [workbench,...buttons].filter(el=>(!match[1]||el.tagName==='BUTTON')&&el.dataset.stage!==undefined&&(!match[2]||el.dataset.stage===match[2]));
 },querySelector(selector){return this.querySelectorAll(selector)[0]??null;},createElement:()=>element()};
 vm.runInNewContext(source,{document,window:{addEventListener(){}},devicePixelRatio:1,console,JSON,Number,Math,Error,Set,URL:{createObjectURL(blob){download=blob;return 'blob:test'},revokeObjectURL(){}},Blob,TextDecoder,fetch,crypto:globalThis.crypto,setTimeout});
 return {ids,buttons,workbench,get,
   async saved(){get('download-json').click();return Buffer.from(await download.arrayBuffer());},
   async open(file){get('file').files=[file];await get('file').listeners.change();}
 };
}
for(const status of ['repaired','error','timeout','cancelled','running','witness','no_failure']){
 const r=structuredClone(report);r.status=status;
 if(status==='no_failure'){delete r.reduction;delete r.repair;}
 const {ids,buttons}=harness(r);
 if(['repaired','witness'].includes(status)){
  assert.match(ids['case-orientation'].textContent,/union should combine both solids.*returns A and drops B/);
  assert.equal(buttons[1].lastChild.textContent.trim(),'Witness');
  assert.match(ids['case-lead'].textContent,/recorded witness/);
  assert.doesNotMatch(ids['case-lead'].textContent,/did not finish/);
  assert.equal(ids['output-title'].textContent,'Observed / B missing (FLOAT)');
  assert.equal(ids.fault.textContent,'Operand B omitted');
  assert.equal(ids['third-detail'].textContent,'Valid inputs; same declared omission family');
 }
 else assert.doesNotMatch(ids['case-orientation'].textContent,/drops B/);
 if(status==='repaired'){
  assert.equal(buttons[2].disabled,false);assert.equal(buttons[3].disabled,false);assert.equal(ids['patch-vertices'].children.length,3);
  assert.equal(ids['vertex-inspector'].hidden,true);
  assert.doesNotThrow(()=>buttons[1].listeners.click(),'witness with reference overlay and no selected vertex');
  assert.equal(ids['vertex-inspector'].hidden,false);
  assert.match(ids.selection.textContent,/Operand A v0 consumes original source indices: 0/);
  ids['vertex-side'].value='1';ids['vertex-side'].listeners.change();
  ids['vertex-index'].value='3';ids['vertex-index'].listeners.input();
  assert.match(ids.selection.textContent,/Operand B v3 consumes original source indices: 3/);
  assert.equal(ids['vertex-index'].max,'3');
  ids['vertex-index'].value='99';ids['vertex-index'].listeners.input();
  assert.match(ids.selection.textContent,/Enter a whole vertex index from 0 to 3/);
  ids['vertex-index'].value='';ids['vertex-index'].listeners.input();
  assert.match(ids.selection.textContent,/Enter a whole vertex index/);
  ids['vertex-index'].value='2';ids['vertex-index'].listeners.input();
  assert.match(ids.selection.textContent,/Operand B v2 consumes original source indices: 2/);
  ids.step.listeners.input();
  assert.match(ids.selection.textContent,/Operand A v0/);
  assert.equal(ids['triangles'].textContent,8);
  assert.doesNotThrow(()=>buttons[2].listeners.click(),'repaired native surfaces');
  assert.equal(ids['vertex-inspector'].hidden,true);
  assert.match(ids.selection.textContent,/Choose Witness/);
  assert.doesNotThrow(()=>buttons[3].listeners.click(),'restored native surfaces');
 }else{
  assert.equal(buttons[2].disabled,true,status);assert.equal(buttons[3].disabled,true,status);assert.equal(ids['patch-vertices'].children.length,0,status);
  if(['error','timeout','cancelled','running'].includes(status)){
   assert.match(ids['receipt-title'].textContent,/Incomplete/);
   assert.match(ids['case-lead'].textContent,/no witness or repair is claimed/);
   assert.equal(buttons[1].disabled,false,'partial stored geometry remains inspectable');
   assert.equal(buttons[1].lastChild.textContent.trim(),'Partial');
   assert.match(ids.selection.textContent,/Choose Partial/);
   assert.equal(ids['input-title'].textContent,'Recorded input solids / A + B');
   assert.equal(ids['output-title'].textContent,'FLOAT / partial baseline output');
   assert.equal(ids.fault.textContent,'Incomplete native run');
   assert.equal(ids.fault.style.color,'var(--muted)');
   assert.equal(ids['third-label'].textContent,'STORED INPUT COUNTS');
   assert.equal(ids.third.textContent,'8 → 8');
   assert.equal(ids['step-count'].textContent,'0 stored contractions');
   assert.match(ids['third-detail'].textContent,/no completed reduction is claimed/);
   assert.doesNotThrow(()=>buttons[1].listeners.click());
   assert.equal(ids['vertex-inspector'].hidden,false);
   assert.equal(ids['input-title'].textContent,'Stored inputs · state 0');
   assert.equal(ids['output-title'].textContent,'Native output / partial record');
   assert.equal(ids.fault.textContent,'Incomplete native run');
   assert.match(ids.selection.textContent,/Operand A v0 consumes original source indices: 0/);
   assert.equal(buttons[2].disabled,true);assert.equal(buttons[3].disabled,true);
  }
  if(status==='no_failure'){
   assert.equal(ids['output-title'].textContent,'FLOAT / recorded output');
   assert.equal(ids['fault'].textContent,'No target omission');
   assert.equal(ids['third'].textContent,'—');
   assert.match(ids['case-headline'].textContent,/No target omission/);
   assert.doesNotMatch(ids['case-lead'].textContent,/full-model intervention/);
  }
 }
}
async function stageImportRegressions(){
 const failures=[];
 for(const prior of ['undo','witness','repaired']){
  try{
   const {ids,buttons,workbench,get}=harness({...structuredClone(report),status:'repaired'});
   buttons.find(b=>b.dataset.stage===prior).listeners.click();
   assert.equal(workbench.dataset.stage,prior);
   const tail=workbench.lastChild;
   tail.textContent='Recorded workbench facts';
   const partial={...structuredClone(report),status:'error'};
   const body=JSON.stringify(partial);
   get('file').files=[new Blob([body])];
   await get('file').listeners.change(); // Actual asynchronous viewer import handler.
   assert.equal(ids.error.hidden,true,'import must finish without viewer error');
   assert.equal(workbench.dataset.stage,'original');
   assert.equal(buttons[2].disabled,true,'Repair must be disabled after import');
   assert.equal(buttons[3].disabled,true,'Undo must be disabled after import');
   assert.equal(buttons[1].disabled,false,'partial geometry remains inspectable');
   assert.equal(buttons[1].lastChild.textContent.trim(),'Partial');
   assert.equal(workbench.lastChild,tail);
   assert.equal(tail.textContent,'Recorded workbench facts','stage relabel must not overwrite workbench content');
   assert.equal(workbench.disabled,false,'workbench is not a stage control');
   assert.equal(workbench.listeners.click,undefined,'workbench must not receive a stage button handler');
   buttons[1].listeners.click();
   assert.equal(ids['input-title'].textContent,'Stored inputs · state 0');
   assert.equal(ids['vertex-inspector'].hidden,false);
   assert.equal(get('file').value,'');
  }catch(error){failures.push(`${prior} → partial: ${error.message}`);}
 }
 assert.deepEqual(failures,[]);
 console.log('PASS: 7 status/ancestry paths and async Undo/Witness/Repair → partial imports; stage selectors exclude the workbench container.');
}

async function nativeTraceAndIdentity(){
 const original = fs.readFileSync(path.join(__dirname,'../docs/presentation/case/report.json'));
 const wrapped = Buffer.from('\uFEFF'+original.toString().replaceAll('\n','\r\n'));
 const native = JSON.parse(original);
 for(const bytes of [original,wrapped]){
  const app = harness(bytes.toString());
  const {get,workbench} = app;
  assert.equal(get('error').hidden,true,get('error').textContent);
  assert.deepEqual(await app.saved(),bytes);
  assert.equal(get('patch-vertices').children.length,13);
  const side = native.repair.accepted.intervention.side;
  const state = native.reduction.operands[side];
  for (const chip of get('patch-vertices').children) {
   chip.click();
   const id = Number(chip.textContent.slice(1));
   const v = state.ancestry.findIndex(entry=>entry.cluster.includes(id));
   assert.equal(workbench.dataset.stage,'witness');
   assert.equal(Number(get('vertex-index').value),v);
   assert.equal(Number(get('triangles').textContent),12);
   get('locate').click();
   assert.equal(workbench.dataset.stage,'original');
   assert.equal(Number(get('triangles').textContent),132);
   assert.ok(get('selection').textContent.includes(state.ancestry[v].cluster.join(', ')));
   get('locate').click();
   assert.equal(Number(get('vertex-index').value),v);
  }
  const corrupt = structuredClone(native);
  corrupt.reduction.operands[side].ancestry[0].cluster.push(999);
  await app.open(new Blob([JSON.stringify(corrupt)]));
  assert.match(get('error').textContent,/ancestry.*previous report remains/);
  assert.deepEqual(await app.saved(),bytes);
  assert.equal(workbench.dataset.stage,'witness');
 }
 let releaseDemo,releaseLocal;
 const demo = new Promise(resolve=>{releaseDemo=resolve});
 const app = harness(null,()=>demo);
 const earlier = app.open({size:original.length,arrayBuffer:()=>new Promise(resolve=>{releaseLocal=resolve})});
 await app.open(new Blob([wrapped]));
 releaseLocal(original);
 await earlier;
 releaseDemo({ok:true,blob:async()=>new Blob([original])});
 await new Promise(resolve=>setImmediate(resolve));
 assert.deepEqual(await app.saved(),wrapped);
 assert.equal(app.get('error').hidden,true);
 assert.equal(app.get('evidence-link').hidden,true);
 const remote = harness(null,async()=>({ok:true,blob:async()=>new Blob([original])}));
 await new Promise(resolve=>setImmediate(resolve));
 assert.deepEqual(await remote.saved(),original);
 await remote.open(new Blob([Buffer.from([0xff])]));
 assert.match(remote.get('error').textContent,/previous report remains/);
 assert.deepEqual(await remote.saved(),original);
 console.log('PASS: 13 source-to-witness round trips, original and BOM/CRLF identity, conflicting ancestry, fetch and stale imports.');
}

async function repairIdentity(){
 const root=path.join(__dirname,'..');
 for (const file of ['docs/presentation/case/report.json','tests/fixtures/native-report.json']) {
  const bytes=fs.readFileSync(path.join(root,file));
  const native=JSON.parse(bytes);
  const page=harness(bytes.toString());
  const {get}=page;
  assert.equal(get('error').hidden,true,get('error').textContent);
  page.buttons[2].click();
  const display=get('third-detail').textContent;
  const [mantissa,exponent]=display.split('≤ ')[1].split('e');
  const fraction=mantissa.split('.')[1]?.length??0;
  const coefficient=BigInt(mantissa.replace('.',''));
  const scale=Number(exponent)-fraction;
  const [n,d='1']=native.repair.accepted.full_check.surface_correspondence.max_vertex_squared_distance_exact.split('/');
  assert.ok(coefficient**2n*BigInt(d)*10n**BigInt(Math.max(0,2*scale)) >=
    BigInt(n)*10n**BigInt(Math.max(0,-2*scale)),display);
  get('patch-vertices').children[0].click();
  const chosen=get('selection').textContent;
  for(const corrupt of [
   r=>r.baseline.operation='DIFFERENCE',
   r=>r.repair.accepted.patch[0].vertex=1,
   r=>r.repair.accepted.patch[0].before[1]+=1,
   r=>r.repair.accepted.patch[0].after[2]+=1,
   r=>r.repair.accepted.patch.pop(),
   r=>r.repair.accepted.full_repaired[0].ancestry[4].cluster=[12],
   r=>r.repair.accepted.witness_repaired[0].ancestry[1].cluster=[99],
   r=>r.repair.accepted.undo_inputs[0].ancestry[0].weights={'0':false},
   r=>r.reduction.operands[0].ancestry[2].weights={},
   r=>r.repair.accepted.full_check.surface_correspondence.vertex_mapping[0]=false,
  ]){
   const bad=structuredClone(native);
   corrupt(bad);
   await page.open(new Blob([JSON.stringify(bad)]));
   assert.equal(get('error').hidden,false,String(corrupt));
   assert.match(get('error').textContent,/previous report remains/);
   assert.equal(page.workbench.dataset.stage,'witness');
   assert.equal(get('selection').textContent,chosen);
   assert.deepEqual(await page.saved(),bytes);
  }
  await page.open(new Blob([bytes]));
  assert.equal(get('error').hidden,true);
  assert.equal(get('patch-vertices').children.length,13);
  for(const chip of get('patch-vertices').children){
   chip.click();get('locate').click();get('locate').click();
   assert.equal(page.workbench.dataset.stage,'witness');
  }
 }
 console.log('PASS: both displayed bounds cover the exact squared distances. 20 contradictory imports retained selection and original bytes.');
}

stageImportRegressions().then(nativeTraceAndIdentity).then(repairIdentity).catch(error=>{console.error(error);process.exitCode=1;});
