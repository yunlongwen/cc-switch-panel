const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const elements = new Map();
const listeners = {};
let legacyBackend=false,writeCalls=0,legacyModel='test-model',legacyLive='test-model',failModels=false,quickAddMode=false;
const legacyWrites=[];
const browserStorage=new Map();
const initialValues={'#connection-name':'<script>alert(1)</script>','#connection-website':'','#connection-notes':'','#model-name':'test-model','#model-effort':'high','#model-verbosity':'','#model-endpoint':'https://example.invalid/v1','#model-wire':'responses','#model-key':''};
function element(selector){
 if(!elements.has(selector)){
  const classes=new Set(),attrs=new Map();
  elements.set(selector,{id:selector.replace(/^#/,''),innerHTML:'',textContent:'',hidden:false,disabled:false,inert:false,value:initialValues[selector]??'',open:false,dataset:{},form:null,type:'button',focused:false,classList:{toggle(k,v){if(v??!classes.has(k))classes.add(k);else classes.delete(k)},add(k){classes.add(k)},remove(k){classes.delete(k)},contains(k){return classes.has(k)}},setAttribute(k,v){attrs.set(k,v)},getAttribute(k){return attrs.get(k)},removeAttribute(k){attrs.delete(k)},hasAttribute(k){return attrs.has(k)},addEventListener(k,fn){this[k]=fn},showModal(){this.open=true},close(){this.open=false},focus(){this.focused=true}});
 }
 return elements.get(selector);
}
const state={ok:true,app:'codex',agents:[{id:'codex',name:'Codex',count:1},{id:'claude',name:'Claude Code',count:0}],providers:[{id:'safe-id',name:'<script>alert(1)</script>',base_url:'https://example.invalid/v1',model:'test-model',is_current:1,notes:'<img src=x>'}],live:{available:true,model:'test-model',reasoning_effort:'high',verbosity:'',base_url:'https://example.invalid/v1',wire_api:'responses'}};
const detail={ok:true,id:'safe-id',name:'<script>alert(1)</script>',is_current:true,revision:'a'.repeat(64),fields:{model:'test-model',reasoning_effort:'high',verbosity:'',base_url:'https://example.invalid/v1',wire_api:'responses',provider_key:'custom',has_key:true},live:state.live};
detail.connection_metadata=true;detail.website_url='';detail.notes='';
state.live.provider_key='custom';
const fieldMap={name:'#connection-name',website_url:'#connection-website',notes:'#connection-notes',model:'#model-name',reasoning_effort:'#model-effort',verbosity:'#model-verbosity',base_url:'#model-endpoint',wire_api:'#model-wire',api_key:'#model-key'};
const quickFieldMap={name:'#f-name',base_url:'#f-base_url',api_key:'#f-api_key',model:'#f-model',wire_api:'#f-wire_api',website_url:'#f-website_url',notes:'#f-notes'};
const drawerTabs=['model','connection','preview'].map(name=>Object.assign(element('#tab-'+name),{dataset:{drawerTab:name}}));
const drawerPanels=['model','connection','preview'].map(name=>Object.assign(element('#panel-'+name),{dataset:{drawerPanel:name}}));
class FakeFormData{constructor(){this.values=Object.fromEntries(Object.entries(quickAddMode?quickFieldMap:fieldMap).map(([k,v])=>[k,element(v).value]))}get(k){return this.values[k]??null}getAll(k){return this.values[k]?[this.values[k]]:[]}*[Symbol.iterator](){yield* Object.entries(this.values)}}
const document={querySelector:element,querySelectorAll(selector){
 if(selector==='[data-drawer-tab]')return drawerTabs;
 if(selector==='[data-drawer-panel]')return drawerPanels;
 if(selector==='#editor [data-close]')return [element('#editor-close'),element('#editor-cancel')];
 if(selector==='dialog')return ['#editor','#result','#login-dialog','#confirm-dialog','#diagnostics-dialog','#model-drawer','#search-dialog'].map(element);
 if(selector==='#model-endpoint,#model-wire,#model-key,#toggle-key')return ['#model-endpoint','#model-wire','#model-key','#toggle-key'].map(element);
 if(selector==='#model-form [name],#model-form [data-effort],#toggle-key')return Object.entries(fieldMap).map(([name,id])=>Object.assign(element(id),{name}));
 return [];
},addEventListener(type,fn){if(type==='keydown')(listeners[type]??=[]).push(fn);else listeners[type]=fn},documentElement:element('html'),body:element('body')};
const context=vm.createContext({console,setTimeout,clearTimeout,URLSearchParams,FormData:FakeFormData,AbortController,localStorage:{getItem(key){return browserStorage.get(key)??null},setItem(key,value){browserStorage.set(key,value)}},document,window:{addEventListener(type,fn){listeners['window:'+type]=fn}},navigator:{clipboard:{writeText:async()=>{}}},fetch:async (path,options={})=>{if(path.startsWith('/api/runtime'))return legacyBackend?{ok:false,status:404,json:async()=>({detail:'Not Found'})}:{ok:true,status:200,json:async()=>({ok:true,api_version:1,build_id:'a'.repeat(12),capabilities:{codex:{model_save:true,connection_metadata:true,connection_auth:true,file_readback:true}}})};if(options.method&&options.method!=='GET')writeCalls++;if(failModels&&(/\/models\?/.test(path)||path.startsWith('/api/models/')))return {ok:true,status:200,json:async()=>({ok:false,error:`Fetching models for 'mengmaai'... Endpoint: https://mengmaai.pro/v1 Error: HTTP 530 <unknown status code> (https://mengmaai.pro/v1/models) api_key=${['sk','test-secret-never-show'].join('-')} <img src=x>`})};if(legacyBackend){if(path.includes('/api/state'))return {ok:true,json:async()=>({ok:true,providers:state.providers.map(p=>({...p,model:legacyModel})),live:{model:legacyLive,base_url:'https://example.invalid/v1',wire_api:'responses'}})};if(path.startsWith('/api/model/safe-id')&&options.method==='POST'){const body=JSON.parse(options.body);legacyWrites.push({path,body});legacyModel=body.model;legacyLive=body.model;return {ok:true,json:async()=>({ok:true,message:'saved'})}}if(path.startsWith('/api/models/safe-id'))return {ok:true,json:async()=>({ok:true,models:['compat-remote-model']})};return {ok:false,status:404,json:async()=>({detail:'Not Found'})}}if(path.includes('/models?')){detail.catalog={models:['remote-model-a','remote-model-b'],updated_at:123456};return {ok:true,json:async()=>({ok:true,models:detail.catalog.models,saved:true,updated_at:123456})}}return {ok:true,json:async()=>path.includes('/api/codex/providers/')?detail:state}}});
element('meta[name="ccswitch-build"]').setAttribute('content','a'.repeat(12));
vm.runInContext(fs.readFileSync('static/app.js','utf8'),context);
(async()=>{
 await new Promise(r=>setTimeout(r,25));
 const html=element('#content').innerHTML;
 assert(element('#runtime-status').innerHTML.includes('页面与服务版本一致'),'matched build identity must be visible');
 assert(html.includes('id="model-catalog"'),'the default workspace presents the model catalog');
 assert(!html.includes('id="model-form"'),'editing controls must not occupy the catalog view');
 assert(element('#model-drawer').innerHTML.includes('id="model-form"'),'the configuration form belongs to the side drawer');
 assert(element('#model-drawer').innerHTML.includes('name="name"'),'connection editing must include the connection display name');
 assert(element('#model-drawer').innerHTML.includes('name="website_url"'));
 assert(element('#model-drawer').innerHTML.includes('name="notes"'));
 assert(html.includes('test-model'));
 assert(html.includes('&lt;script&gt;'));
 assert(!html.includes('<script>')&&!html.includes('<img src=x>'),'untrusted provider names must be escaped');
 assert.equal(element('#connection').textContent,'本机配置已连接');
 assert.equal(vm.runInContext('dirty',context),false);
 assert.equal(element('#apply-model').disabled,true);
 element('#connection-name').value='Renamed connection';
 element('#connection-website').value='https://provider.invalid';element('#connection-notes').value='Edited note';
 vm.runInContext('syncDraft()',context);
 assert.equal(vm.runInContext('dirty',context),true,'renaming a connection must enable saving');
 const metadataFetch=context.fetch;let metadataBody;
 context.fetch=async(path,options={})=>{if(path.startsWith('/api/codex/providers/safe-id/model')&&options.method==='PUT')metadataBody=JSON.parse(options.body);return metadataFetch(path,options)};
 await vm.runInContext('saveModel({preventDefault(){},target:document.querySelector("#model-form"),submitter:{value:"apply"}})',context);
 assert.equal(metadataBody.name,'Renamed connection');
 assert.equal(metadataBody.website_url,'https://provider.invalid');assert.equal(metadataBody.notes,'Edited note');
 context.fetch=metadataFetch;
 element('#connection-name').value=initialValues['#connection-name'];element('#connection-website').value='';element('#connection-notes').value='';
 await vm.runInContext('load()',context);
 // Older model endpoints may accept and discard unknown fields. Do not enable
 // connection metadata unless the endpoint explicitly advertises it.
 delete detail.connection_metadata;
 await vm.runInContext('load()',context);
 assert(element('#model-drawer').innerHTML.includes('更新并重启面板服务'));
 assert(!Object.hasOwn(vm.runInContext('codexValues()',context),'name'));
 detail.connection_metadata=true;
 await vm.runInContext('load()',context);
 // A failed sync must be retryable without changing the already-saved draft.
 vm.runInContext("codexDetail={...codexDetail,live:{...codexDetail.live,model:'stale-file-model'}};syncDraft()",context);
 assert.equal(element('#apply-model').disabled,false,'a current connection with a stale file must allow reapplying');
 const beforeReapply=writeCalls;
 await vm.runInContext('saveModel({preventDefault(){},target:document.querySelector("#model-form"),submitter:{value:"apply"}})',context);
 assert.equal(writeCalls,beforeReapply+1,'unchanged saved settings must actually be submitted for reapplication');
 assert(element('#content').innerHTML.includes('data-edit-connection="safe-id"'),'API address editing must be directly available in connection details');
 vm.runInContext("page='providers';renderProviders()",context);
 assert(element('#content').innerHTML.includes('data-edit-connection="safe-id"'),'connection cards must expose address and credential editing');
 const deleteFetch=context.fetch;
 const cleanupWarning='连接已删除，/model 目录清理未完成。';
 context.fetch=async(path,options)=>options?.method==='DELETE'
   ?{ok:true,json:async()=>({ok:true,message:cleanupWarning})}:deleteFetch(path,options);
 const deleteButton=element('#delete-button');
 deleteButton.dataset.delete='safe-id';
 listeners.click({target:{closest(){return deleteButton}}});
 vm.runInContext('settleConfirm(true)',context);
 await new Promise(r=>setTimeout(r,10));
 assert.equal(element('#toast').textContent,cleanupWarning);
 context.fetch=deleteFetch;
 const connectionEdit=element('#connection-edit-button');
 connectionEdit.dataset.editConnection='safe-id';connectionEdit.setAttribute('data-edit-connection','safe-id');
 listeners.click({target:{closest(){return connectionEdit}}});
 await new Promise(r=>setTimeout(r,10));
 assert(element('#model-drawer').open,'editing a connection must open the form, not just select a workspace');
 assert.equal(vm.runInContext('page',context),'models');
 element('#model-drawer').close();
 const originalFetch=context.fetch;
 state.providers.push({...state.providers[0],id:'second',is_current:0});
 context.fetch=async(path,options)=>path.startsWith('/api/codex/providers/second/model')
   ?{ok:false,status:503,json:async()=>({error:'temporary failure'})}:originalFetch(path,options);
 await vm.runInContext("openModelDrawer(undefined,'second','connection')",context);
 assert.equal(element('#model-drawer').open,false,'failed loading must not open the previous connection configuration');
 assert.equal(vm.runInContext('codexDetail',context),null,'stale details must not survive a failed load');
 context.fetch=originalFetch;state.providers.pop();
 await vm.runInContext("modelProvider='safe-id';load()",context);
 element('#model-name').value='changed-model';
 element('#model-key').value='SUPER-SECRET';
 vm.runInContext('syncDraft()',context);
 assert.equal(vm.runInContext('dirty',context),true);
 assert.equal(element('#apply-model').disabled,false);
 assert(element('#config-preview').innerHTML.includes('changed-model'));
 assert(element('#stored-preview').innerHTML.includes('changed-model'));
 assert(!element('#changes-summary').innerHTML.includes('SUPER-SECRET'),'change summaries must not expose credentials');
 assert(!element('#config-preview').innerHTML.includes('SUPER-SECRET'),'live preview must never contain API keys');
 let blocked=false;
 listeners['window:beforeunload']({preventDefault(){blocked=true}});
 assert(blocked,'unsaved changes protect navigation away from the page');
 await vm.runInContext('openModelDrawer()',context);
 assert(element('#model-drawer').open,'model cards open a real configuration drawer');
 const closing=vm.runInContext('closeModelDrawer()',context);
 assert(element('#confirm-dialog').open,'closing an edited drawer requires an explicit discard decision');
 vm.runInContext('settleConfirm(false)',context);
 await closing;
 assert(element('#model-drawer').open,'cancelled discard must keep the drawer and draft open');
 element('#model-drawer').close();
 vm.runInContext('dirty=false;openWorkspaceSearch()',context);
 assert(element('#search-dialog').open);
 assert(element('#command-search-results').innerHTML.includes('test-model'));
 assert(!element('#command-search-results').innerHTML.includes('<script>'));
 element('#search-dialog').close();
 await vm.runInContext('fetchModelList()',context);
 assert(element('#model-catalog').innerHTML.includes('remote-model-a'),'remote results must populate the actual catalog');
 vm.runInContext('dirty=false',context);await vm.runInContext('load()',context);
 assert(element('#model-catalog').innerHTML.includes('remote-model-a'),'a refreshed workspace must restore its saved model catalog');
 assert.equal(state.providers[0].model,'test-model','syncing a directory must preserve the selected model');
 vm.runInContext("page='workbench';commandPath=[];commandInfo={commands:[{name:'skills',description:'Skill tools'}]};renderCommands()",context);
 assert.match(element('#content').innerHTML,/data-open-group="skills"/);
 assert(!element('#content').innerHTML.includes('data-open-group="proxy"'));
 vm.runInContext("commandInfo={commands:[]};renderCommands()",context);
 assert.match(element('#content').innerHTML,/当前 CLI 没有可用/);
 assert(!element('#content').innerHTML.includes('id="command-form"'));
 vm.runInContext("page='workbench';commandPath=['provider','add'];commandInfo={fields:[{name:'--config',value:true,description:'Raw JSON'}]};renderCommands()",context);
 assert(element('#content').innerHTML.includes('data-field="--config"'));
 vm.runInContext("selected='claude';page='models';renderAgentOverview()",context);
 assert(element('#content').innerHTML.includes('专属体验逐步完善'));
 assert(element('#content').innerHTML.includes('data-page="providers"'));
 vm.runInContext("commandPath=['auth','login'];renderCommands()",context);
 assert(element('#content').innerHTML.includes('切换到 Codex'));
 vm.runInContext("selected='codex';renderCommands()",context);
 assert(element('#content').innerHTML.includes('id="start-login"'));
 // Default-type buttons outside a form must remain clickable; native submit
 // buttons associated with a form must retain browser validation and submit.
 vm.runInContext("navigate=async()=>{globalThis.navigated=true}",context);
 const button=element('#outside-button');button.type='submit';button.dataset.page='providers';
 listeners.click({target:{closest(){return button}}});
 await new Promise(r=>setTimeout(r,1));
 assert.equal(context.navigated,true);
 context.navigated=false;button.form={};
 listeners.click({target:{closest(){return button}}});
 assert.equal(context.navigated,false);
 vm.runInContext("applyTheme('dark')",context);
 assert.equal(document.documentElement.getAttribute('data-theme'),'dark');
 legacyBackend=true;
 await vm.runInContext("selected='codex';page='models';dirty=false;load()",context);
 assert(element('#content').innerHTML.includes('id="model-catalog"'),'an older backend keeps its model catalog');
 assert.equal(vm.runInContext('backendReadOnly',context),true);
 assert(element('#error').textContent.includes('可以修改模型名称'));
 assert(element('#error').textContent.includes('重启面板服务'),'legacy mode must explain why full connection editing is unavailable');
 assert(!Object.hasOwn(vm.runInContext('codexValues()',context),'name'),'unsupported metadata must never be silently submitted');
 assert.equal(vm.runInContext('backendMode',context),'prototype');
 assert.equal(element('#apply-model').disabled,false,'an unverified legacy file must allow reapplying saved settings');
 const beforeWrites=writeCalls;
 await assert.rejects(vm.runInContext("post('/api/providers',{})",context),/不支持此配置操作/);
 assert.equal(writeCalls,beforeWrites,'incompatible backend mutations must be blocked before sending a request');
 element('#model-name').value='compatibility-saved-model';
 vm.runInContext('syncDraft()',context);
 assert.equal(element('#apply-model').disabled,false,'the existing model save API must enable model-name editing');
 assert.equal(vm.runInContext('codexValues().api_key',context),'','unsupported credential fields must never be submitted');
 await vm.runInContext('saveModel({preventDefault(){},target:document.querySelector("#model-form"),submitter:{value:"apply"}})',context);
 vm.runInContext('clearTimeout(toastTimer)',context);
 assert.equal(legacyModel,'compatibility-saved-model');
 assert.equal(legacyLive,'compatibility-saved-model');
 assert.deepEqual(legacyWrites[0].body,{model:'compatibility-saved-model'},'legacy save must send only the supported model field');
 assert(element('#model-catalog').innerHTML.includes('compatibility-saved-model'));
 await vm.runInContext('fetchModelList()',context);
 assert(element('#model-catalog').innerHTML.includes('compat-remote-model'),'model discovery uses the installed endpoint');
 await vm.runInContext('load()',context);
 assert(element('#model-catalog').innerHTML.includes('compat-remote-model'),'legacy discovery must survive refresh in this browser');
 const patched=context.patchCompatibleRootModel("# keep\nmodel = \"old\" # current\n[other]\nmodel = \"nested\"\n","new","old");
 assert(patched.includes('model = "new" # current'));
 assert(patched.includes('model = "nested"'));
 assert.throws(()=>context.patchCompatibleRootModel("model = \"external\"\n","new","old"),/其他操作/);

 const catalogBeforeFailure=vm.runInContext('JSON.stringify(remoteModels)',context);
 element('#model-name').value='saved-despite-list-failure';
 vm.runInContext('syncDraft()',context);
 failModels=true;
 const failed=await vm.runInContext('fetchModelList()',context);
 assert.equal(failed.ok,false);
 assert.equal(vm.runInContext('modelFetchFeedback.info.code',context),530);
 assert(element('#catalog-fetch-feedback').innerHTML.includes('HTTP 530'));
 assert(element('#drawer-fetch-feedback').innerHTML.includes('手动配置'));
 assert(!element('#drawer-fetch-feedback').innerHTML.includes('sk-test-secret-never-show'),'diagnostics must redact credentials');
 assert(!element('#drawer-fetch-feedback').innerHTML.includes('<img src=x>'),'raw provider responses must be escaped');
 assert.equal(vm.runInContext('JSON.stringify(remoteModels)',context),catalogBeforeFailure,'a failed discovery must not clear the previous model list');
 assert.equal(element('#model-name').value,'saved-despite-list-failure','draft text must survive upstream failures');
 assert.equal(element('#apply-model').disabled,false,'upstream discovery failures must not lock manual model saves');
 await vm.runInContext('saveModel({preventDefault(){},target:document.querySelector("#model-form"),submitter:{value:"apply"}})',context);
 vm.runInContext('clearTimeout(toastTimer)',context);
 assert.equal(legacyModel,'saved-despite-list-failure');
 assert.equal(legacyLive,'saved-despite-list-failure');
 failModels=false;
 await vm.runInContext('fetchModelList()',context);
 assert.equal(vm.runInContext('modelFetchFeedback.status',context),'success');
 assert.equal(element('#catalog-fetch-feedback').hidden,true);
 assert.equal(context.classifyModelFetchError(new Error('HTTP 401 Unauthorized')).code,401);
 assert(context.classifyModelFetchError(new Error('request timed out')).title.includes('超时'));
 assert.equal(vm.runInContext("esc('\"<x>')",context),'&quot;&lt;x&gt;');
 // Runtime negotiation failures must never masquerade as a missing old endpoint.
 legacyBackend=false;
 const normalFetch=context.fetch;
 const runtimeInfo={ok:true,api_version:1,build_id:'b'.repeat(12),capabilities:{codex:{model_save:true,connection_metadata:true,connection_auth:true,file_readback:true}}};
 let runtimeReply={ok:true,status:200,json:async()=>runtimeInfo};
 let stateReads=0;
 context.fetch=async(path,options={})=>{if(path.startsWith('/api/runtime'))return runtimeReply;if(path.startsWith('/api/state'))stateReads++;return normalFetch(path,options)};
 await vm.runInContext('dirty=false;load()',context);
 assert(element('#runtime-status').innerHTML.includes('页面与服务版本不同'));
 assert(element('#runtime-status').innerHTML.includes('诊断详情'));
 assert.equal(vm.runInContext('connectionMetadataSupported()',context),true,'compatible mismatch must retain advertised capabilities');
 runtimeInfo.build_id=null;
 await vm.runInContext('load()',context);
 assert(element('#runtime-status').innerHTML.includes('版本尚未确认'));
 runtimeInfo.build_id='a'.repeat(12);
 runtimeInfo.capabilities.codex.connection_metadata=false;
 runtimeInfo.capabilities.codex.connection_auth=false;
 runtimeInfo.capabilities.codex.file_readback=false;
 await vm.runInContext('load()',context);
 element('#model-endpoint').value='https://must-not-save.invalid';element('#model-key').value='MUST-NOT-SEND';
 assert.equal(vm.runInContext('connectionMetadataSupported()',context),false);
 assert.equal(vm.runInContext('codexValues().base_url',context),detail.fields.base_url);
 assert.equal(vm.runInContext('codexValues().api_key',context),'');
 assert.equal(element('#model-endpoint').disabled,true,'unsupported auth inputs must actually be disabled');
 assert.equal(element('#model-key').disabled,true);
 assert.equal(vm.runInContext('liveMatch()',context),false);
 runtimeInfo.capabilities.codex.model_save=false;
 await vm.runInContext('load()',context);
 assert.equal(element('#apply-model').disabled,true);
 assert.equal(element('#model-name').disabled,true,'unsupported model editing must disable its input');
 assert(element('#runtime-status').innerHTML.includes('地址与认证'));
 assert.equal(vm.runInContext("guardRuntimeWrite('/api/codex/providers/safe-id/models','POST','codex')",context),undefined,'read-only model discovery must stay available');
 assert.equal(vm.runInContext("guardRuntimeWrite('/api/providers/safe-id/test','POST','codex')",context),undefined,'connection diagnostics are independent of model saving');
 const blockedWrites=writeCalls;
 await assert.rejects(vm.runInContext("api('/api/codex/providers/safe-id/model',{method:'PUT',body:'{}'})",context),/不支持|未提供/);
 assert.equal(writeCalls,blockedWrites);
 for(const [reply,expected] of [
  [{ok:false,status:401,json:async()=>({})},'401'],
  [{ok:false,status:403,json:async()=>({})},'403'],
  [{ok:false,status:503,json:async()=>({})},'503'],
  [{ok:true,status:200,json:async()=>{throw new Error('invalid json')}},'无效'],
  [{ok:true,status:200,json:async()=>({...runtimeInfo,api_version:2})},'不兼容'],
  [{ok:true,status:200,json:async()=>({ok:true})},'无效'],
  [{ok:true,status:200,json:async()=>({...runtimeInfo,build_id:'<img src=x>'})},'无效'],
  [{ok:true,status:200,json:async()=>({...runtimeInfo,capabilities:{codex:{model_save:'yes'}}})},'无效'],
 ]){
  runtimeReply=reply;const beforeState=stateReads;
  await vm.runInContext('load()',context);
  assert.equal(vm.runInContext('runtimeState.status',context),'error');
  assert.equal(vm.runInContext('codexDetail',context),null);
  assert(element('#runtime-status').innerHTML.includes(expected));
  assert(!element('#runtime-status').innerHTML.includes('<img src=x>'));
  assert.equal(stateReads,beforeState,'failed runtime negotiation must not continue as legacy');
  await assert.rejects(vm.runInContext("post('/api/providers',{})",context),/读取|确认|版本/);
 }
 // A genuine runtime 404 permits existing endpoint negotiation, but it cannot
 // establish new metadata capability even if an old detail response has a flag.
 runtimeReply={ok:false,status:404,json:async()=>({})};
 await vm.runInContext('load()',context);
 assert.equal(vm.runInContext('runtimeState.status',context),'legacy');
 assert.equal(vm.runInContext('connectionMetadataSupported()',context),false);
 assert.equal(vm.runInContext('modelEditingSupported()',context),true);
 // Network rejection is a failure, not a 404.
 context.fetch=async(path,options)=>{if(path.startsWith('/api/runtime'))throw new TypeError('network down');return normalFetch(path,options)};
 await vm.runInContext('load()',context);
 assert(element('#runtime-status').innerHTML.includes('网络'));
 // Exercise actual timeout cancellation without waiting for the production timeout.
 const nativeSetTimeout=context.setTimeout;
 context.setTimeout=(fn,delay)=>nativeSetTimeout(fn,delay===8000?1:delay);
 context.fetch=(path,options)=>path.startsWith('/api/runtime')?new Promise((resolve,reject)=>options.signal.addEventListener('abort',()=>reject(Object.assign(new Error('aborted'),{name:'AbortError'})))):normalFetch(path,options);
 await vm.runInContext('load()',context);
 assert(element('#runtime-status').innerHTML.includes('超时'));
 context.setTimeout=nativeSetTimeout;
 // A delayed older probe must not overwrite the latest refresh result.
 let releaseOld;
 context.fetch=(path,options)=>path.startsWith('/api/runtime')?new Promise(resolve=>{releaseOld=resolve}):normalFetch(path,options);
 const oldLoad=vm.runInContext('load()',context);
 context.fetch=normalFetch;
 await vm.runInContext('load()',context);
 releaseOld({ok:false,status:404,json:async()=>({})});await oldLoad;
 assert.equal(vm.runInContext('runtimeState.status',context),'ready');
 assert(element('#runtime-status').innerHTML.includes('页面与服务版本一致'));
 // The actual refresh button must preserve a draft when discard is cancelled.
 const reloadButton=element('#runtime-reload-button');reloadButton.setAttribute('data-reload-runtime','');
 const readsBeforeDiscard=stateReads;vm.runInContext('dirty=true',context);
 listeners.click({target:{closest(){return reloadButton}}});
 assert(element('#confirm-dialog').open);
 vm.runInContext('settleConfirm(false)',context);await new Promise(r=>setTimeout(r,1));
 assert.equal(vm.runInContext('dirty',context),true);
 assert.equal(stateReads,readsBeforeDiscard);
 vm.runInContext('dirty=false',context);
 // A late detail response for an older refresh must not replace the new one.
 let releaseDetail,detailStarted;
 const detailWaiting=new Promise(resolve=>{detailStarted=resolve});
 context.fetch=async(path,options)=>{if(path.startsWith('/api/codex/providers/safe-id/model')){detailStarted();return new Promise(resolve=>{releaseDetail=resolve})}return normalFetch(path,options)};
 const olderDetailLoad=vm.runInContext('load()',context);await detailWaiting;
 context.fetch=normalFetch;await vm.runInContext('load()',context);
 releaseDetail({ok:true,json:async()=>({...detail,name:'STALE CONNECTION',id:'second'})});await olderDetailLoad;
 assert.equal(vm.runInContext('codexDetail.id',context),'safe-id');
 assert(!element('#model-drawer').innerHTML.includes('STALE CONNECTION'));
 // A stale drawer opener must not put its requested model into another connection.
 state.providers.push({...state.providers[0],id:'second',is_current:0});
 let releaseOpener;
 context.fetch=(path,options)=>path.startsWith('/api/runtime')?new Promise(resolve=>{releaseOpener=resolve}):normalFetch(path,options);
 const staleOpener=vm.runInContext("dirty=false;openModelDrawer('STALE-MODEL','second')",context);
 await new Promise(resolve=>setTimeout(resolve,1));
 context.fetch=normalFetch;await vm.runInContext("modelProvider='safe-id';load()",context);
 const desiredModel=element('#model-name').value;
 releaseOpener({ok:true,status:200,json:async()=>({...runtimeInfo,capabilities:{codex:{model_save:true,connection_metadata:true,connection_auth:true,file_readback:true}}})});
 await staleOpener;
 assert.equal(element('#model-drawer').open,false,'obsolete opener must stay closed');
 assert.equal(element('#model-name').value,desiredModel,'obsolete opener must never inject a model into a newer connection');
 state.providers.pop();
 // Codex capability flags must not block another Agent's existing editor.
 runtimeReply={ok:true,status:200,json:async()=>({...runtimeInfo,capabilities:{codex:{model_save:false,connection_metadata:false,connection_auth:false,file_readback:false}}})};
 context.fetch=async(path,options)=>path.startsWith('/api/runtime')?runtimeReply:normalFetch(path,options);
 await vm.runInContext("selected='claude';page='providers';load()",context);
 assert.equal(vm.runInContext("guardRuntimeWrite('/api/providers/safe-id','PUT','claude')",context),undefined);
 assert(element('#content').innerHTML.includes('data-edit="safe-id"'));
 context.fetch=normalFetch;await vm.runInContext("selected='codex';page='models';load()",context);
 // Optional diagnostics capabilities must not affect older saves.
 assert(!element('#content').innerHTML.includes('data-check-config'),'old capability response must keep diagnostics unavailable');
 const diagnosticsFetch=context.fetch;
 let diagnosticReads=0;
 const diagnosis={ok:true,id:'safe-id',name:'<img src=x>',is_current:true,checked_at:1700000000,status:'mismatch',file_status:'valid',saved_status:'valid',session_status:'unverified',profile_configured:true,fields:[{key:'model',saved:'saved-model',file:'file-model',matches:false}]};
 let diagnosisResponse={ok:true,status:200,json:async()=>diagnosis};
 context.fetch=async(path,options)=>{
  if(path.startsWith('/api/runtime')){const reply=await diagnosticsFetch(path,options);const data=await reply.json();data.capabilities.codex.diagnostics=true;return {ok:true,status:200,json:async()=>data}}
  if(path.includes('/diagnostics')){diagnosticReads++;return diagnosisResponse}
  return diagnosticsFetch(path,options);
 };
 await vm.runInContext('load()',context);
 assert(element('#content').innerHTML.includes('data-check-config'));
 element('#model-name').value='UNSAVED-DRAFT';vm.runInContext('syncDraft()',context);
 const beforeDiagnosticWrites=writeCalls;
 await vm.runInContext('checkConfiguration()',context);
 assert.equal(writeCalls,beforeDiagnosticWrites);
 assert(element('#diagnostics-dialog').open);
 assert(element('#diagnostics-body').innerHTML.includes('saved-model'));
 assert(element('#diagnostics-body').innerHTML.includes('file-model'));
 assert(element('#diagnostics-body').innerHTML.includes('尚未验证运行会话'));
 assert(element('#diagnostics-body').innerHTML.includes('profile'));
 assert(!element('#diagnostics-body').innerHTML.includes('<img src=x>'));
 assert.equal(element('#model-name').value,'UNSAVED-DRAFT');assert.equal(vm.runInContext('dirty',context),true);
 diagnosisResponse={ok:false,status:503,json:async()=>({error:'SENSITIVE-RAW-ERROR'})};
 await vm.runInContext('checkConfiguration()',context);
 assert(element('#diagnostics-body').innerHTML.includes('503'));
 assert(!element('#diagnostics-body').innerHTML.includes('SENSITIVE-RAW-ERROR'));
 assert.equal(element('#apply-model').disabled,false,'diagnostic failure must not lock saving');
 diagnosisResponse={ok:false,status:409,json:async()=>({error:'RAW-CONFLICT'})};
 await vm.runInContext('checkConfiguration()',context);
 assert(element('#diagnostics-body').innerHTML.includes('配置已变化'));
 diagnosisResponse={ok:true,status:200,json:async()=>({ok:true})};
 await vm.runInContext('checkConfiguration()',context);
 assert(element('#diagnostics-body').innerHTML.includes('无效'));
 diagnosisResponse={ok:true,status:200,json:async()=>({...diagnosis,fields:[null]})};
 await vm.runInContext('checkConfiguration()',context);
 assert(element('#diagnostics-body').innerHTML.includes('无效'));
 const diagnosticsTimer=context.setTimeout;
 context.setTimeout=(fn,delay)=>diagnosticsTimer(fn,delay===8000?1:delay);
 const diagnosticsNetwork=context.fetch;
 context.fetch=(path,options)=>path.includes('/diagnostics')?new Promise((resolve,reject)=>options.signal.addEventListener('abort',()=>reject(Object.assign(new Error('abort'),{name:'AbortError'})))):diagnosticsNetwork(path,options);
 await vm.runInContext('checkConfiguration()',context);
 assert(element('#diagnostics-body').innerHTML.includes('超时'));
 context.setTimeout=diagnosticsTimer;context.fetch=diagnosticsNetwork;
 // Closing the dialog while a check is pending invalidates its response.
 let releaseDiagnosis;
 const capabilityFetch=context.fetch;
 context.fetch=(path,options)=>path.includes('/diagnostics')?new Promise(resolve=>{releaseDiagnosis=resolve}):capabilityFetch(path,options);
 const delayedDiagnosis=vm.runInContext('checkConfiguration()',context);
 vm.runInContext('closeDiagnostics()',context);
 releaseDiagnosis({ok:true,status:200,json:async()=>diagnosis});await delayedDiagnosis;
 assert.equal(element('#diagnostics-dialog').open,false);
 assert(!element('#diagnostics-body').innerHTML.includes('saved-model'));
 // A refresh also invalidates an older check without losing another provider's state.
 const staleDiagnosis=vm.runInContext('checkConfiguration()',context);
 vm.runInContext('dirty=false',context);context.fetch=capabilityFetch;await vm.runInContext('load()',context);
 releaseDiagnosis({ok:true,status:200,json:async()=>diagnosis});await staleDiagnosis;
 assert.equal(element('#diagnostics-dialog').open,false);
 // A structured partial save keeps input and a persistent result in the drawer.
 element('#model-name').value='PARTIALLY-SAVED';vm.runInContext('syncDraft()',context);
 const saveFetch=context.fetch;
 context.fetch=async(path,options)=>path.includes('/model?')&&options?.method==='PUT'?{ok:false,status:409,json:async()=>({ok:false,error:'Saved, file not synchronized',saved:true,applied:false,stage:'file_sync'})}:saveFetch(path,options);
 await vm.runInContext('saveModel({preventDefault(){},target:document.querySelector("#model-form"),submitter:{value:"apply"}})',context);
 assert.equal(element('#model-name').value,'PARTIALLY-SAVED');
 assert.equal(vm.runInContext('dirty',context),true);
 assert(element('#drawer-save-feedback').innerHTML.includes('已保存'));
 assert(element('#drawer-save-feedback').innerHTML.includes('data-check-config'));
 assert(element('#save-feedback').innerHTML.includes('文件尚未同步'));
 assert.equal(vm.runInContext('saveReceipt.stage',context),'file_sync');
 const partialReload=element('#partial-reload');partialReload.setAttribute('data-reload-runtime','');
 listeners.click({target:{closest(){return partialReload}}});
 assert(element('#confirm-dialog').open,'partial save reload must protect the retained draft');
 vm.runInContext('settleConfirm(false)',context);await new Promise(resolve=>setTimeout(resolve,1));
 assert.equal(element('#model-name').value,'PARTIALLY-SAVED');
 assert.equal(vm.runInContext('saveReceipt.stage',context),'file_sync');
 // A revision conflict has no committed-save receipt.
 context.fetch=async(path,options)=>path.includes('/model?')&&options?.method==='PUT'?{ok:false,status:409,json:async()=>({ok:false,error:'revision conflict'})}:saveFetch(path,options);
 await vm.runInContext('saveModel({preventDefault(){},target:document.querySelector("#model-form"),submitter:{value:"apply"}})',context);
 assert.notEqual(vm.runInContext('saveReceipt?.saved',context),true);
 // Verified save feedback survives only the save-triggered reload.
 context.fetch=async(path,options)=>path.includes('/model?')&&options?.method==='PUT'?{ok:true,status:200,json:async()=>({ok:true,saved:true,applied:true,stage:'verified',message:'saved'})}:saveFetch(path,options);
 await vm.runInContext('saveModel({preventDefault(){},target:document.querySelector("#model-form"),submitter:{value:"apply"}})',context);
 assert(element('#save-feedback').innerHTML.includes('已保存并核对文件'));
 assert(element('#save-feedback').innerHTML.includes('尚未验证运行会话'));
 await vm.runInContext('load()',context);
 assert.equal(element('#save-feedback').hidden,true,'manual refresh cannot retain an old success as a new fact');
 // The primary apply button retries the committed revision without sending the form again.
 const committed='b'.repeat(64);
 const submitApply=()=>{
  const button=element('#apply-model');
  assert.equal(button.disabled,false,'the primary apply action must be available');
  button.value='apply';
  return listeners.submit({preventDefault(){},target:element('#model-form'),submitter:button});
 };
 const partialResponse=stage=>({ok:false,status:409,json:async()=>({ok:false,error:'partial',saved:true,applied:false,stage,revision:committed})});
 for(const stage of ['apply','file_sync']){
  await vm.runInContext('load()',context);
  await vm.runInContext('openModelDrawer()',context);
  element('#model-name').value='new-model-'+stage;
  element('#model-key').value='test-replacement';
  vm.runInContext('syncDraft()',context);
  const writes=[];
  context.fetch=async(path,options={})=>{
   if(!options.method||options.method==='GET')return saveFetch(path,options);
   writes.push({path,method:options.method,body:options.body});
   if(options.method==='PUT'||writes.length===2)return partialResponse(stage);
   return {ok:true,status:200,json:async()=>({ok:true,saved:true,applied:true,stage:'verified',revision:committed,live:{...state.live,model:'new-model-'+stage}})};
  };
  await submitApply();
  await submitApply();
  assert.equal(writes[1].path,'/api/providers/safe-id/switch?revision='+committed+'&app=codex');
  assert.equal(writes[1].method,'POST');
  assert(!writes[1].body?.includes('test-replacement'));
  assert.equal(element('#model-key').value,'');
  assert.equal(vm.runInContext('dirty',context),false);
  assert(element('#apply-model').innerHTML.includes('重试'));
  element('#model-name').value='discard-this-edit';vm.runInContext('syncDraft()',context);
  // Rebuilding the drawer replaces its feedback element in the browser.
  elements.delete('#drawer-save-feedback');
  listeners.click({target:{closest(){return element('#reset-model')}}});
  assert(element('#drawer-save-feedback').innerHTML.includes('已保存'));
  assert(element('#drawer-save-feedback').innerHTML.includes('data-check-config'));
  assert(element('#model-drawer').innerHTML.includes('value="new-model-'+stage+'"'));
  await submitApply();
  assert.deepEqual(writes.map(w=>w.method),['PUT','POST','POST']);
  assert.equal(writes[2].path,writes[1].path);
  assert(element('#save-feedback').innerHTML.includes('已保存并核对文件'));
  context.fetch=saveFetch;
 }
 // A later edit is a new save against the committed revision.
 await vm.runInContext('load()',context);
 element('#model-name').value='first-committed';element('#model-key').value='first-key';
 vm.runInContext('syncDraft()',context);
 const editedWrites=[];
 context.fetch=async(path,options={})=>{
  if(!options.method||options.method==='GET')return saveFetch(path,options);
  editedWrites.push({path,method:options.method,body:JSON.parse(options.body)});
  return editedWrites.length===1?partialResponse('apply'):{ok:false,status:409,json:async()=>({ok:false,error:'revision conflict'})};
 };
 await submitApply();
 element('#model-name').value='newer-draft';vm.runInContext('syncDraft()',context);
 assert(!element('#apply-model').innerHTML.includes('重试'));
 await submitApply();
 assert.equal(editedWrites[1].method,'PUT');
 assert.equal(editedWrites[1].body.revision,committed);
 assert.equal(editedWrites[1].body.model,'newer-draft');
 assert.equal(editedWrites[1].body.api_key,'');
 assert.equal(vm.runInContext('dirty',context),true);
 assert.equal(element('#model-name').value,'newer-draft');
 assert.equal(element('#model-error').textContent,'revision conflict');
 assert.equal(element('#apply-model').disabled,true,'a conflict needs a fresh revision before another save');
 // Delayed retry results must not overwrite a newer workspace, and transient failures remain retryable.
 for(const outcome of ['stale','missing','refresh']){
  context.fetch=saveFetch;await vm.runInContext('load()',context);
  element('#model-name').value='pending-'+outcome;vm.runInContext('syncDraft()',context);
  let attempts=0,releaseSwitch;
  context.fetch=async(path,options={})=>{
   if(options.method==='PUT')return partialResponse('file_sync');
   if(options.method==='POST'){
    attempts++;
    if(attempts===1)throw new Error('offline');
    if(outcome==='refresh')return new Promise(resolve=>{releaseSwitch=resolve});
    return {ok:false,status:outcome==='stale'?409:404,json:async()=>({ok:false,error:'请重新读取配置'})};
   }
   return saveFetch(path,options);
  };
  await submitApply();await submitApply();
  assert.equal(element('#model-error').textContent,'offline');
  const retryResult=submitApply();
  if(outcome==='refresh'){
   await vm.runInContext('load()',context);
   releaseSwitch(partialResponse('apply'));
  }
  await retryResult;
  assert.equal(attempts,2);
  if(outcome==='refresh')assert.equal(element('#save-feedback').hidden,true);
  else assert.equal(element('#apply-model').disabled,true);
 }
 context.fetch=saveFetch;await vm.runInContext('load()',context);
 vm.runInContext('runtimeState.info.capabilities.codex.file_readback=false',context);
 element('#model-name').value='saved-without-readback';vm.runInContext('syncDraft()',context);
 let limitedWrites=0;
 context.fetch=async(path,options={})=>{
  if(options.method){limitedWrites++;return partialResponse('apply')}
  return saveFetch(path,options);
 };
 await submitApply();
 assert.equal(element('#apply-model').disabled,true);
 await listeners.submit({preventDefault(){},target:element('#model-form'),submitter:element('#apply-model')});
 assert.equal(limitedWrites,1);
 context.fetch=saveFetch;
 // Codex quick-add exposes manual model entry and never persists the draft key in browser storage.
 legacyBackend=false;vm.runInContext("selected='codex';runtimeState={status:'ready',info:{capabilities:{codex:{connection_validation:true}}}};providerEditor()",context);
 const addHtml=element('#editor-fields').innerHTML;
 assert(addHtml.includes('id="fetch-draft-models"'));
 assert(addHtml.includes('list="codex-draft-models"'));
 assert(addHtml.includes('Responses')&&addHtml.includes('Anthropic Messages'));
 assert(addHtml.includes('检测会调用所选模型 API 一次'));
 element('#f-name').value='Draft';element('#f-base_url').value='https://api.example/v1';
 element('#f-api_key').value='private-draft-key';element('#f-model').value='';element('#model-name').value='';
 const draftFetch=context.fetch;let discoveryBody;
 context.fetch=async(path,options={})=>{if(path.startsWith('/api/codex/connections/models')){discoveryBody=JSON.parse(options.body);return {ok:true,status:200,json:async()=>({ok:true,models:['real-model']})}}return draftFetch(path,options)};
 await vm.runInContext('fetchDraftModels()',context);
 assert.equal(discoveryBody.model,'');
 assert(element('#draft-status').textContent.includes('获取到 1 个模型'));
 assert(element('#codex-draft-models').innerHTML.includes('real-model'));
 assert(![...browserStorage.values()].some(value=>String(value).includes('private-draft-key')));
 let releaseModels;
 context.fetch=async(path,options={})=>path.startsWith('/api/codex/connections/models')?new Promise(resolve=>{releaseModels=()=>resolve({ok:true,status:200,json:async()=>({ok:true,models:['stale-model']})})}):draftFetch(path,options);
 const pendingModels=vm.runInContext('fetchDraftModels()',context);
 element('#f-api_key').value='changed-key';vm.runInContext('draftChanged()',context);releaseModels();await pendingModels;
 assert(!element('#codex-draft-models').innerHTML.includes('stale-model'),'field changes invalidate an older discovery response');
 element('#editor').close();context.fetch=draftFetch;
 element('#model-drawer').open=true;
 const tabEvent={key:'ArrowRight',target:{closest(selector){return selector==='[data-drawer-tab]'?drawerTabs[0]:null}},preventDefault(){this.defaultPrevented=true}};
 listeners.keydown.forEach(handler=>handler(tabEvent));
 assert.equal(tabEvent.defaultPrevented,true,'drawer tabs must support arrow-key navigation');
 assert.equal(drawerTabs[1].getAttribute('aria-selected'),'true');
 assert.equal(drawerPanels[1].hidden,false);
 assert.equal(drawerTabs[1].focused,true);
 const leftEvent={key:'ArrowLeft',target:{closest(selector){return selector==='[data-drawer-tab]'?drawerTabs[0]:null}},preventDefault(){this.defaultPrevented=true}};
 listeners.keydown.forEach(handler=>handler(leftEvent));
 assert.equal(leftEvent.defaultPrevented,true);
 assert.equal(drawerTabs[2].getAttribute('aria-selected'),'true','left arrow wraps to the final tab');
 const endEvent={key:'End',target:{closest(selector){return selector==='[data-drawer-tab]'?drawerTabs[1]:null}},preventDefault(){this.defaultPrevented=true}};
 listeners.keydown.forEach(handler=>handler(endEvent));
 assert.equal(drawerTabs[2].getAttribute('aria-selected'),'true','End moves to the final tab');
 assert.equal(drawerPanels[2].hidden,false);
 assert.equal(drawerTabs[2].getAttribute('tabindex'),'0');
 assert.equal(drawerTabs[1].getAttribute('tabindex'),'-1');
 const homeEvent={key:'Home',target:{closest(selector){return selector==='[data-drawer-tab]'?drawerTabs[2]:null}},preventDefault(){this.defaultPrevented=true}};
 listeners.keydown.forEach(handler=>handler(homeEvent));
 assert.equal(drawerTabs[0].getAttribute('aria-selected'),'true','Home moves to the first tab');
 assert.equal(drawerPanels[0].hidden,false);
 // Submission keeps feedback available and prevents dismissing a pending quick-add.
 quickAddMode=true;
 vm.runInContext("runtimeState={status:'ready',info:{capabilities:{codex:{connection_validation:true}}}};providerEditor()",context);
 element('#f-name').value='Draft';element('#f-base_url').value='https://api.example/v1';element('#f-api_key').value='draft-secret';element('#f-model').value='draft-model';
 let releaseValidation;
 const beforeValidation=context.fetch;
 context.fetch=(path,options)=>path.includes('/connections/validate')?new Promise(resolve=>{releaseValidation=()=>resolve({ok:false,status:400,json:async()=>({error:'The selected model rejected validation'})})}):beforeValidation(path,options);
 const submitPromise=element('#editor-form').submit({preventDefault(){this.defaultPrevented=true},target:element('#editor-form')});
 await new Promise(resolve=>setTimeout(resolve,0));
 assert.equal(element('#editor-fields').inert,true,'editable fields are frozen while validation is pending');
 assert.equal(element('#editor-form').getAttribute('aria-busy'),'true');
 assert.equal(element('#editor-close').disabled,true,'dialog close controls are disabled while validation is pending');
 assert.equal(element('#editor-error').hidden,true);
 const cancelEvent={preventDefault(){this.defaultPrevented=true}};element('#editor').cancel(cancelEvent);
 assert.equal(cancelEvent.defaultPrevented,true,'Escape must not dismiss an in-flight submission');
 element('#editor').click({target:element('#editor'),clientX:-1,clientY:-1});
 assert.equal(element('#editor').open,true,'a backdrop click must not dismiss an in-flight submission');
 assert.equal(element('#editor-error').inert,false,'the error region remains outside the inert fields');
 releaseValidation();await submitPromise;
 assert.equal(element('#editor').open,true,'validation failure keeps the draft dialog open');
 assert.match(element('#editor-error').textContent,/rejected validation/);
 assert.equal(element('#editor-error').focused,true,'submission failure focuses the accessible error region');
 assert.equal(element('#f-model').value,'draft-model','validation failure keeps the model draft');
 assert.equal(element('#f-api_key').value,'draft-secret','validation failure keeps the credential draft in the open form');
 assert.equal(element('#editor-fields').inert,false,'editable fields are restored after the request');
 assert.equal(element('#editor-form').getAttribute('aria-busy'),undefined);
 context.fetch=beforeValidation;element('#editor').close();quickAddMode=false;
 context.fetch=diagnosticsFetch;
 const resourceReads=[],resourceWrites=[];let matchedAfterSave=false,writeError=null;
 const skillCapabilities={enable:true,disable:true,sync:true,discover:false,install:false,update:false,uninstall:false};
 const caps={model_save:true,connection_metadata:true,connection_auth:true,file_readback:true,mcp_management:true,skills_management:true};
 const resourceBackend=async(path,options={})=>{
  resourceReads.push(path);
  let data;
  if(path.startsWith('/api/runtime'))data={ok:true,api_version:1,build_id:'a'.repeat(12),capabilities:{codex:caps}};
  else if(path.startsWith('/api/state'))data=state;
  else if(options.method==='PUT'||options.method==='POST'){
   resourceWrites.push([path,JSON.parse(options.body)]);
   data=path.includes('/mcp')?{ok:true,saved:true,synced:false,sync_status:'mismatch',message:'已保存，文件尚未同步'}:{ok:true,stage:'verified',message:'已核对'};
  }else if(path.startsWith('/api/codex/mcp'))data={ok:true,items:[{id:'sample',name:'Sample MCP',enabled_codex:true,description:'',sync_status:matchedAfterSave?'matched':'mismatch',server_config:{command:'tester',env:{TOKEN:'••••••••'}}}]};
  else if(path.startsWith('/api/codex/skills'))data={ok:true,capabilities:skillCapabilities,items:[{id:'skill-id',directory:'demo',name:'Demo skill',installed:true,enabled_codex:false,live_status:'absent',other_apps:['claude'],source:null}]};
  else data={ok:true,items:[]};
  if(path.startsWith('/api/codex/mcp')||path.startsWith('/api/codex/skills'))data.write_error=writeError;
  return {ok:true,json:async()=>data};
 };
 context.fetch=resourceBackend;
 await vm.runInContext("selected='codex';page='mcp';load()",context);
 assert(resourceReads.some(path=>path.startsWith('/api/codex/mcp')),'Codex MCP reads verified server configuration');
 assert(element('#content').innerHTML.includes('data-mcp-sync="sample"'),'a mismatched saved server can retry');
 assert(!element('#content').innerHTML.includes('TOKEN'),'list avoids showing raw configuration');
 vm.runInContext("resourceEditor('sample')",context);
 assert(element('#editor-fields').innerHTML.includes('name="enabled_codex"'));
 assert(!element('#editor-fields').innerHTML.includes('name="apps"'));
 listeners.input({target:{id:'f-name',closest:s=>s==='#editor-form'}});
 const closeMcp=vm.runInContext('closeResourceEditor()',context);
 assert(element('#confirm-dialog').open);
 vm.runInContext('settleConfirm(false)',context);await closeMcp;
 assert(element('#editor').open,'cancelling discard keeps MCP draft');
 const previousFormData=context.FormData;
 context.FormData=class extends Map{constructor(){super([['id','sample'],['name','Sample MCP'],['config','{"command":"tester","env":{"TOKEN":"••••••••"}}'],['description','edited'],['enabled_codex','on']])}};
 matchedAfterSave=true;
 await element('#editor-form').submit({preventDefault(){},target:element('#editor-form')});
 context.FormData=previousFormData;
 assert.equal(resourceWrites.at(-1)[1].create,false);
 assert.equal(resourceWrites.at(-1)[1].enabled_codex,true);
 assert.equal(resourceWrites.at(-1)[1].config.env.TOKEN,'••••••••');
 assert.match(element('#content').innerHTML,/已保存，文件尚未同步/);
 assert(element('#content').innerHTML.includes('data-mcp-sync="sample"'),'a failed CLI operation can retry even if file readback matches');
 const fireClick=async(button)=>{
  listeners.click({target:{closest:()=>button}});
  await new Promise(resolve=>setImmediate(resolve));
 };
 const retryButton=element('#retry-sample');retryButton.dataset.mcpSync='sample';retryButton.setAttribute('data-mcp-sync','sample');
 await fireClick(retryButton);
 assert.equal(resourceWrites.at(-1)[0],'/api/codex/mcp/sync?app=codex','clicking the retry button calls the sync endpoint');
 await vm.runInContext("page='skills';load()",context);
 const skillMarkup=element('#content').innerHTML;
 assert(skillMarkup.includes('已安装')&&skillMarkup.includes('Codex 未启用'));
 assert(skillMarkup.includes('data-skill-action="enable"')&&skillMarkup.includes('data-skill-action="sync"'));
 assert(!skillMarkup.includes('data-skill-action="uninstall"')&&!skillMarkup.includes('data-skill-action="discover"'));
 assert(element('#create').hidden,'unavailable install action stays hidden');
 assert(!resourceReads.some(path=>path.includes('/skills/discover')),'opening skills never polls remote sources');
 assert(!skillMarkup.includes('id="skill-market-form"'),'older services do not advertise the marketplace');
 skillCapabilities.marketplace=true;
 skillCapabilities.install=true;
 await vm.runInContext('load()',context);
 assert.match(element('#content').innerHTML,/id="skill-market-form"/);
 assert(!resourceReads.some(path=>path.includes('/marketplace')),'opening the market does not contact skills.sh');
 const marketRow={name:'Demo <skill>',source:'acme/tools',skillId:'demo-skill',installs:87};
 let pendingSearch,marketError=false,marketSearches=[],marketInstalled=false,failInstall;
 let rejectFirstInstall=true;
 context.fetch=async(path,options={})=>{
  if(path.startsWith('/api/codex/skills/marketplace?')){
   marketSearches.push(path);
   const q=new URL(path,'http://panel.test').searchParams.get('q');
   if(q==='first')await new Promise(resolve=>pendingSearch=resolve);
   if(marketError)return {ok:false,status:502,json:async()=>({error:'上游搜索暂不可用'})};
   return {ok:true,json:async()=>({ok:true,items:q==='none'?[]:[{...marketRow,name:q==='first'?'Stale result':marketRow.name}]})};
  }
  if(path.startsWith('/api/codex/skills/marketplace/install')){
   if(rejectFirstInstall){
    await new Promise(resolve=>failInstall=resolve);
    return {ok:false,status:503,json:async()=>({error:'仓库读取失败'})};
   }
   marketInstalled=true;
  }
  if(marketInstalled&&path.startsWith('/api/codex/skills?'))return {ok:true,json:async()=>({
   ok:true,capabilities:skillCapabilities,items:[{id:'acme/tools:demo-skill',directory:'demo-skill',source:'acme/tools',installed:true,enabled_codex:true,live_status:'present'}]
  })};
  return resourceBackend(path,options);
 };
 const marketSubmit=query=>{
  element('#skill-market-query').value=query;
  listeners.input({target:element('#skill-market-query')});
  return listeners.submit({target:element('#skill-market-form'),preventDefault(){}});
 };
 await marketSubmit('a');
 assert.equal(marketSearches.length,0);
 const firstSearch=marketSubmit('first');
 assert.match(element('#skill-market-status').textContent,/搜索中|正在搜索/);
 await marketSubmit('demo & tool');
 assert.equal(new URL(marketSearches.at(-1),'http://panel.test').searchParams.get('q'),'demo & tool');
 pendingSearch();await firstSearch;
 assert.match(element('#skill-market-results').innerHTML,/Demo &lt;skill&gt;/);
 assert(!element('#skill-market-results').innerHTML.includes('Stale result'));
 const installMarket=element('#install-market-demo');
 installMarket.dataset={marketInstall:'demo-skill',marketSource:'acme/tools'};
 installMarket.setAttribute('data-market-install','demo-skill');
 const writesBeforeMarket=resourceWrites.length;
 await fireClick(installMarket);
 assert(element('#confirm-dialog').open);
 assert.match(element('#confirm-description').textContent,/acme\/tools/);
 assert.match(element('#confirm-description').textContent,/demo-skill/);
 vm.runInContext('settleConfirm(false)',context);
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(resourceWrites.length,writesBeforeMarket);
 await fireClick(installMarket);
 vm.runInContext('settleConfirm(true)',context);
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(element('#skill-market-query').disabled,true,'pending installation retains its result context');
 failInstall();await new Promise(resolve=>setImmediate(resolve));
 assert.match(element('#skill-market-status').textContent,/仓库读取失败/);
 assert.equal(element('#skill-market-query').disabled,false);
 assert.match(element('#skill-market-results').innerHTML,/data-market-install="demo-skill"/);
 rejectFirstInstall=false;
 await fireClick(installMarket);
 vm.runInContext('settleConfirm(true)',context);
 await new Promise(resolve=>setImmediate(resolve));
 assert.deepEqual(resourceWrites.at(-1),['/api/codex/skills/marketplace/install?app=codex',{source:'acme/tools',skillId:'demo-skill',name:marketRow.name}]);
 assert.match(element('#skill-market-results').innerHTML,/已安装/);
 assert(!element('#skill-market-results').innerHTML.includes('data-market-install'));
 await marketSubmit('none');
 assert.match(element('#skill-market-status').textContent,/没有找到|未找到/);
 marketError=true;
 await marketSubmit('flaky');
 assert.match(element('#skill-market-status').textContent,/上游搜索暂不可用/);
 assert.equal(element('#skill-market-query').value,'flaky');
 assert(!element('#skill-market-results').innerHTML.includes('data-market-install'));
 await fireClick(installMarket);
 assert(!element('#confirm-dialog').open,'stale marketplace buttons cannot start installs');
 context.fetch=resourceBackend;
 skillCapabilities.install=false;
 caps.skills_management=false;
 await vm.runInContext("load()",context);
 assert(!element('#content').innerHTML.includes('data-skill-action')&&element('#create').hidden);
 assert(!element('#content').innerHTML.includes('data-create'),'legacy empty list must stay read-only');
 caps.skills_management=true;skillCapabilities.uninstall=true;skillCapabilities.update=true;
 await vm.runInContext('load()',context);
 assert(!element('#content').innerHTML.includes('data-skill-action="update"'),'source-less installation cannot update');
 const countBeforeUninstall=resourceWrites.length;
 const removeSkill=vm.runInContext("runSkill('uninstall',{spec:'skill-id'})",context);
 assert(element('#confirm-dialog').open);
 assert.match(element('#confirm-description').textContent,/Demo skill.*本地或来源未知/s);
 assert.match(element('#confirm-description').textContent,/claude/);
 vm.runInContext('settleConfirm(false)',context);await removeSkill;
 assert.equal(resourceWrites.length,countBeforeUninstall);
 const enableButton=element('#enable-skill');enableButton.dataset={skillAction:'enable',id:'skill-id'};
 await fireClick(enableButton);
 assert.equal(resourceWrites.at(-1)[0],'/api/codex/skills/enable?app=codex');
 assert.deepEqual(resourceWrites.at(-1)[1],{spec:'skill-id'});
 skillCapabilities.discover=true;
 await vm.runInContext('load()',context);
 const discoverButton=element('#discover-skills');discoverButton.dataset.skillAction='discover';
 await fireClick(discoverButton);
 assert(element('#editor-fields').innerHTML.includes('name="spec"'),'discovery query uses the CLI spec field');
 element('#editor').close();
 writeError='数据库和 CLI 路径不一致';
 await vm.runInContext('load()',context);
 assert(element('#content').innerHTML.includes(writeError));
 assert.match(element('#content').innerHTML,/<button[^>]*data-skill-action="enable"[^>]* disabled/);
 assert.match(element('#content').innerHTML,/<button[^>]*data-skill-action="discover"(?![^>]*disabled)[^>]*>/);
 const countWhenBlocked=resourceWrites.length;
 await fireClick(enableButton);
 assert.equal(resourceWrites.length,countWhenBlocked,'stale event targets cannot write with a known path mismatch');
 await vm.runInContext("page='mcp';load()",context);
 assert(element('#content').innerHTML.includes(writeError)&&element('#create').disabled);
 assert.match(element('#content').innerHTML,/<button[^>]*data-resource-edit="sample"[^>]* disabled/);
 await fireClick(retryButton);
 assert.equal(resourceWrites.length,countWhenBlocked);
 vm.runInContext('clearTimeout(toastTimer)',context);
 console.log('Runtime negotiation, capability gates, refresh races, legacy saves, catalog and drawer tests passed.');
})().catch(error=>{console.error(error);process.exitCode=1});
