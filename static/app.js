'use strict';
const $ = selector => document.querySelector(selector);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths = {
 search:'<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',eye:'<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
 sliders:'<path d="M4 7h6m4 0h6M4 17h10m4 0h2"/><circle cx="12" cy="7" r="2"/><circle cx="16" cy="17" r="2"/>',
 layers:'<path d="m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5"/>',
 fingerprint:'<path d="M7 9a5 5 0 0 1 10 0v4M4 10V9a8 8 0 0 1 16 0v3M10 17V9a2 2 0 0 1 4 0v8M6 13v4m12-1v3M10 21v-1m4 1v-1"/>',
 grid:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
 chevronDown:'<path d="m6 9 6 6 6-6"/>',server:'<rect x="3" y="3" width="18" height="7" rx="2"/><rect x="3" y="14" width="18" height="7" rx="2"/><path d="M7 6.5h.01M7 17.5h.01"/>',
 menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',moon:'<path d="M20.5 13A9 9 0 0 1 11 3.5 9 9 0 1 0 20.5 13Z"/>',sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
 refresh:'<path d="M20 7v5h-5M4 17v-5h5M6 6a8 8 0 0 1 13 3M5 15a8 8 0 0 0 13 3"/>',plus:'<path d="M12 5v14M5 12h14"/>',close:'<path d="m6 6 12 12M6 18 18 6"/>',
 shield:'<path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6l8-3Z"/><path d="m8 12 3 3 5-6"/>',code:'<path d="m8 7-5 5 5 5m8-10 5 5-5 5M14 4l-4 16"/>',
 globe:'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',bolt:'<path d="m13 2-9 12h7l-1 8 10-12h-7l1-8Z"/>',
 check:'<path d="m5 12 4 4L19 6"/>',copy:'<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V3H3v13h5"/>',file:'<path d="M14 2H5v20h14V7l-5-5Z"/><path d="M14 2v6h5M8 13h8M8 17h5"/>',
 link:'<path d="m10 13 4-4M8 16l-1 1a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0m2 1 1-1a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0" transform="translate(1 1)"/>',
 key:'<circle cx="8" cy="8" r="5"/><path d="m12 12 9 9m-4-4 3-3m-6 0 3-3"/>',arrow:'<path d="M5 12h14m-5-5 5 5-5 5"/>',info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v.01"/>',
 save:'<path d="M5 3h12l4 4v14H3V3h2Z"/><path d="M7 3v6h9V3M7 21v-8h10v8"/>',rocket:'<path d="M14 4c3-2 6-1 6-1s1 3-1 6l-7 7-5-5 7-7ZM7 11l-4 1 3 3m6 1-1 4-3-3M5 18l-2 3 4-1"/><circle cx="16" cy="7" r="1.5"/>',
 activity:'<path d="M2 12h5l3-8 4 16 3-8h5"/>',spark:'<path d="m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z"/>',clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'
};
function icon(name){return `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${paths[name]||paths.grid}</svg>`}
function hydrateIcons(){document.querySelectorAll('[data-icon]').forEach(el=>{el.innerHTML=icon(el.dataset.icon)})}
const logos = {codex:'⌘',claude:'✳',gemini:'✦','open-code':'◧',hermes:'H','open-claw':'♧',pi:'π'};
const groups = {auth:'账号与授权',provider:'供应商高级功能',mcp:'MCP',prompts:'提示词',skills:'Skills',config:'配置与同步',proxy:'本地代理',settings:'偏好设置',failover:'故障转移',sessions:'会话',hermes:'Hermes',daemon:'守护进程',env:'环境检查',deeplink:'深链接导入'};
const pages = {models:['让模型配置，回归简单。','为 Codex 选择合适的模型与连接，专注下一次创造。','添加连接'],providers:['每一个好模型，都需要好连接。','集中管理服务地址与凭据，为不同任务准备合适的连接。','添加连接'],mcp:['扩展 Agent 的工具边界。','统一管理 MCP 服务，为不同 Agent 按需启用。','新增服务'],prompts:['把工作方式，交给提示词。','管理可复用的提示词，让 Agent 更懂你的工作习惯。','新增提示词'],skills:['给 Agent 多一点可能。','管理已安装技能，跨 Agent 复用你的工作能力。','安装技能'],workbench:['为进阶配置，保留空间。','通过本机 cc-switch 命令管理代理、备份、同步与集成。','']};
let selected='codex', page='models', state=null, items=[], commandPath=[], commandInfo=null, editor=null, requestId=0;
let modelProvider=null, codexDetail=null, dirty=false, baseline='', remoteModels=[], toastTimer, loginJob=null, loginTimer=null, confirmResolve=null;
let skillCapabilities={},resourceFeedback=null,resourceBusy=false,resourceDraft=false,resourceListReady=false,resourceWriteError=null;
let marketQuery='',marketRows=[],marketMessage='',marketSequence=0,marketSearching=false,marketInstalling=false;
const managedResource=()=>selected==='codex'&&['mcp','skills'].includes(page);
const resourceSupported=()=>managedResource()&&runtimeCapability(page+'_management');
function normalizeWorkspaceState(raw){
  const value={...raw,providers:Array.isArray(raw.providers)?raw.providers:[]};
  if(!Array.isArray(value.agents)){
    backendReadOnly=true;backendMode='prototype';
    const names={codex:'Codex',claude:'Claude Code',gemini:'Gemini','open-code':'OpenCode',hermes:'Hermes','open-claw':'OpenClaw',pi:'Pi'};
    value.agents=Object.entries(names).map(([id,name])=>({id,name,count:id==='codex'?value.providers.length:0}));
    if(selected!=='codex')value.providers=[];
  }
  value.live=value.live&&typeof value.live.available==='boolean'?value.live:{available:Boolean(selected==='codex'&&value.live?.model),...(value.live||{})};
  return value;
}
function readOnlyModelDetail(p,live){return {ok:true,id:p.id,name:p.name,is_current:Boolean(p.is_current),revision:'',live,fields:{model:p.model||'',base_url:p.base_url||'',wire_api:p.wire_api||'',reasoning_effort:'',verbosity:'',provider_key:'',has_key:Boolean(p.key_masked),credential_status_known:Boolean(p.key_masked)}}}

let runtimeState={status:'checking',info:null};
let editorReceipt=null,editorModels=[],editorValidationSeq=0;
function runtimeCapability(name){return runtimeState.status==='ready'&&runtimeState.info.capabilities.codex[name]===true}
async function probeRuntime(){
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),8000);
  try{
    const response=await fetch('/api/runtime',{signal:controller.signal,cache:'no-store'});
    if(response.status===404)return {status:'legacy',info:null};
    if(!response.ok)return {status:'error',info:null,message:`服务能力读取失败 · HTTP ${response.status}。请检查认证和服务状态。`};
    let info;try{info=await response.json()}catch(error){if(controller.signal.aborted)throw error;return {status:'error',info:null,message:'服务能力接口返回无效 JSON，请检查面板服务。'}}
    const fail=message=>({status:'error',info:null,message});
    if(!info||info.ok!==true||!Number.isInteger(info.api_version))return fail('服务能力响应格式无效，无法确认编辑能力。');
    if(info.api_version!==1)return fail('页面与服务接口版本不兼容，请更新面板服务并重新加载页面。');
    const caps=info.capabilities?.codex;
    if(!(info.build_id===null||typeof info.build_id==='string'&&/^[0-9a-f]{12}$/.test(info.build_id))||
       !caps||!['model_save','connection_metadata','connection_auth','file_readback'].every(k=>typeof caps[k]==='boolean'))
      return fail('服务能力响应格式无效，无法确认编辑能力。');
    return {status:'ready',info};
  }catch(error){
    return {status:'error',info:null,message:error.name==='AbortError'?'服务能力读取超时，请检查服务后重试。':'服务能力读取失败，请检查网络连接后重试。'};
  }finally{clearTimeout(timer)}
}
function renderRuntimeStatus(){
  const region=$('#runtime-status');if(!region)return;
  const pageBuild=document.querySelector('meta[name="ccswitch-build"]')?.getAttribute('content')||null;
  const {status,info}=runtimeState;
  let message='正在确认服务版本与编辑能力…';
  if(status==='legacy')message='当前服务未提供版本信息；已确认支持的旧接口可继续使用，完整编辑需更新并重启面板服务。';
  else if(status==='error')message=runtimeState.message;
  else if(status==='ready')message=!pageBuild||!info.build_id?'服务版本尚未确认，按实际接口能力提供编辑。':pageBuild===info.build_id?'页面与服务版本一致':'页面与服务版本不同，当前仅开放服务已支持的操作；请更新服务或重新加载页面。';
  if(status==='ready'&&info?.version)message+=' · v'+info.version;
  if(status==='ready'){const caps=info.capabilities.codex,missing=[];if(!caps.model_save)missing.push('模型保存');if(!caps.connection_metadata)missing.push('连接名称、网站与备注');if(!caps.connection_auth)missing.push('地址与认证');if(!caps.file_readback)missing.push('文件回读验证');if(missing.length)message+=' 当前服务未提供：'+missing.join('、')+'。'}
  region.classList.toggle('runtime-warning',status==='error'||status==='legacy'||status==='ready'&&(!info.build_id||pageBuild!==info.build_id));
  region.innerHTML=`<div class="runtime-summary"><span role="status">${esc(message)}</span><button type="button" class="text-button" data-reload-runtime ${status==='checking'?'disabled':''}>${icon('refresh')}重新读取</button></div><details><summary>诊断详情</summary><dl><div><dt>版本</dt><dd>${esc(info?.version||'未知')}</dd></div><div><dt>页面构建</dt><dd>${esc(pageBuild||'未知')}</dd></div><div><dt>服务构建</dt><dd>${esc(info?.build_id||'未知')}</dd></div><div><dt>接口版本</dt><dd>${esc(info?.api_version??'未知')}</dd></div></dl></details>`;
}
function guardRuntimeWrite(path,method,target){
  if(target!=='codex'||['GET','HEAD','OPTIONS'].includes(method))return;
  if(['checking','error'].includes(runtimeState.status))throw new Error('服务能力尚未确认，请重新读取后再保存。');
  if(runtimeState.status!=='ready')return;
  const diagnostic=method==='POST'&&/^\/api\/(?:codex\/)?providers\/[^/]+\/(models|test|check|quota)$/.test(path);
  const providerWrite=!diagnostic&&/^\/api\/(?:codex\/)?providers(?:\/|$)/.test(path);
  if(providerWrite&&!runtimeCapability('model_save'))throw new Error('当前服务不支持 Codex 模型保存。');
  if(method==='PUT'&&/^\/api\/providers\/[^/]+$/.test(path)&&
     (!runtimeCapability('connection_auth')||!runtimeCapability('connection_metadata')))
    throw new Error('当前服务未提供完整连接编辑，请使用模型配置中已支持的字段。');
}

let diagnosticsSequence=0,diagnosticsController=null,saveReceipt=null;
function diagnosticsSupported(){return selected==='codex'&&runtimeCapability('diagnostics')}
function closeDiagnostics(){diagnosticsSequence++;diagnosticsController?.abort();diagnosticsController=null;$('#diagnostics-dialog').close();$('#diagnostics-body').innerHTML=''}
function validDiagnostics(data,pid){
  const statuses=['matched','mismatch','inactive','unavailable'],fileStatuses=['valid','missing','denied','invalid','unreadable'];
  return data?.ok===true&&data.id===pid&&typeof data.name==='string'&&typeof data.is_current==='boolean'&&
    Number.isFinite(data.checked_at)&&statuses.includes(data.status)&&fileStatuses.includes(data.file_status)&&
    ['valid','invalid'].includes(data.saved_status)&&data.session_status==='unverified'&&typeof data.profile_configured==='boolean'&&
    Array.isArray(data.fields)&&data.fields.every(row=>row&&['model','reasoning_effort','verbosity','provider_key','base_url','wire_api'].includes(row.key)&&typeof row.saved==='string'&&typeof row.file==='string'&&typeof row.matches==='boolean');
}
function diagnosticsMarkup(data){
  const states={matched:'保存配置与服务器文件一致',mismatch:'保存配置与服务器文件存在差异',inactive:'此连接尚未启用',unavailable:'当前无法完成文件核对'};
  const files={valid:'文件可读且格式有效',missing:'服务器配置文件不存在',denied:'没有读取服务器配置文件的权限',invalid:'服务器配置格式或字段类型无效',unreadable:'服务器配置文件暂时无法读取'};
  const labels={model:'模型',reasoning_effort:'推理级别',verbosity:'详细程度',provider_key:'供应商',base_url:'API 地址',wire_api:'API 协议'};
  return `<div class="diagnostic-summary"><strong>${esc(states[data.status])}</strong><p>${esc(data.name)} · ${esc(new Date(data.checked_at*1000).toLocaleString('zh-CN'))}</p></div><ul class="diagnostic-checks"><li>数据库：${data.is_current?'当前选择':'独立配置，尚未启用'}${data.saved_status==='invalid'?'；保存的配置格式无效':''}</li><li>服务器文件：${esc(files[data.file_status])}</li><li>Codex 会话：尚未验证运行会话</li></ul>${data.fields.length?`<div class="diagnostic-table-wrap"><table class="diagnostic-table"><thead><tr><th>字段</th><th>保存值</th><th>文件值</th></tr></thead><tbody>${data.fields.map(row=>`<tr class="${row.matches?'':'diagnostic-diff'}"><th>${esc(labels[row.key])}${row.matches?'':' · 不同'}</th><td>${esc(row.saved||'默认 / 未设置')}</td><td>${esc(row.file||'默认 / 未设置')}</td></tr>`).join('')}</tbody></table></div>`:''}${data.profile_configured?'<p class="notice">文件设置了默认 profile，它可能覆盖根配置。请核对实际启动使用的配置。</p>':''}<details class="diagnostic-help"><summary>如何确认 Codex 实际使用的模型</summary><p>在目标终端新开 Codex 会话，使用 <code>/status</code> 查看模型。若仍不同，请核对 <code>--model</code>、<code>--config</code>、<code>--profile</code>，以及运行账户和 <code>CODEX_HOME</code>。profile 可能来自独立配置文件。面板只核对服务器文件，无法读取已有会话的实际参数。</p></details>`;
}
async function checkConfiguration(){
  if(!diagnosticsSupported()||!modelProvider||savingModel)return;
  diagnosticsController?.abort();const controller=new AbortController();diagnosticsController=controller;
  const sequence=++diagnosticsSequence,pid=modelProvider,loadId=requestId;
  const current=()=>sequence===diagnosticsSequence&&pid===modelProvider&&selected==='codex'&&loadId===requestId;
  $('#diagnostics-body').innerHTML='<p role="status">正在核对保存配置与服务器文件…</p>';
  if(!$('#diagnostics-dialog').open)$('#diagnostics-dialog').showModal();
  const timer=setTimeout(()=>controller.abort(),8000);
  try{
    const response=await fetch('/api/codex/providers/'+encodeURIComponent(pid)+'/diagnostics',{signal:controller.signal,cache:'no-store'});
    if(!current())return;
    if(!response.ok)throw Object.assign(new Error('diagnostics request failed'),{status:response.status});
    let data;try{data=await response.json()}catch(error){if(controller.signal.aborted)throw error;throw Object.assign(new Error('invalid'),{invalid:true})}
    if(!current())return;
    if(!validDiagnostics(data,pid))throw Object.assign(new Error('invalid'),{invalid:true});
    $('#diagnostics-body').innerHTML=diagnosticsMarkup(data);
  }catch(error){
    if(!current())return;
    const message=error.name==='AbortError'?'配置检查超时，请稍后重试。':error.invalid?'配置检查返回无效响应，请更新服务后重试。':error.status===409?'检查期间配置已变化，请重新检查。':error.status?`配置检查失败 · HTTP ${error.status}。你仍可继续编辑配置。`:'配置检查失败，请检查网络后重试。';
    $('#diagnostics-body').innerHTML=`<p class="notice error" role="alert">${esc(message)}</p>`;
  }finally{clearTimeout(timer);if(sequence===diagnosticsSequence)diagnosticsController=null}
}
function pendingApplyRevision(){
  if(selected!=='codex'||backendMode!=='modern'||saveReceipt?.provider!==modelProvider)return null;
  return saveReceipt.revision||null;
}
function renderSaveFeedback(){
  const visible=saveReceipt&&selected==='codex'&&saveReceipt.provider===modelProvider;
  const receipt=saveReceipt;
  const messages={verified:'已保存并核对文件',saved:'已保存；尚未核对服务器文件',apply:'已保存，但应用未完成',file_sync:'已保存，但服务器文件尚未同步'};
  const html=visible?`<div class="save-receipt ${receipt.saved&&!['apply','file_sync'].includes(receipt.stage)?'':'save-receipt-warning'}" role="status"><strong>${esc(messages[receipt.stage]||'保存未完成')}</strong><p>${receipt.saved?'此结果仅对应本次保存，尚未验证运行会话。':'请处理保存错误后重试。'}</p><div class="save-receipt-actions"><button type="button" class="text-button" data-reload-runtime>重新读取</button>${diagnosticsSupported()?'<button type="button" class="text-button" data-check-config>检查配置</button>':''}</div></div>`:'';
  for(const selector of ['#save-feedback','#drawer-save-feedback']){const region=$(selector);if(region){region.innerHTML=html;region.hidden=!visible}}
}

function storageGet(k){try{return localStorage.getItem(k)}catch{return null}}
function storageSet(k,v){try{localStorage.setItem(k,v);return true}catch{return false}}
function toast(message){$('#toast').textContent=message;$('#toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').hidden=true,5000)}
function showError(error){$('#error').textContent=error.message;$('#error').hidden=false}
async function api(path,options={},target=selected){guardRuntimeWrite(path,options.method||'GET',target);if(backendReadOnly&&options.method&&!['GET','HEAD'].includes(options.method)&&!compatibilityWriteAllowed(path,options.method,target))throw new Error(modelEditingSupported()?'当前运行的服务不支持此配置操作；可先在模型面板中修改模型名称。':'当前后端没有可识别的保存接口，无法安全写入配置。');const res=await fetch(path+(path.includes('?')?'&':'?')+'app='+encodeURIComponent(target),{...options,headers:{'Content-Type':'application/json',...options.headers}});const j=await res.json().catch(()=>({error:'服务器返回了无效响应'}));if(!res.ok||j.ok===false){const error=new Error(j.error||j.detail?.[0]?.msg||`请求失败 (${res.status})`);error.status=res.status;error.field=typeof j.field==='string'?j.field:null;error.saved=j.saved===true;error.applied=j.applied===true;error.stage=['apply','file_sync'].includes(j.stage)?j.stage:null;error.revision=typeof j.revision==='string'&&/^[a-f0-9]{64}$/.test(j.revision)?j.revision:null;throw error}return j}
function post(path,data={},target=selected){
  if(backendMode==='prototype'&&target==='codex'){
    let match=path.match(/^\/api\/providers\/([^/]+)\/(switch|test|models)$/);
    if(match){if(match[2]==='switch'){path='/api/switch';data={id:decodeURIComponent(match[1])}}else path='/api/'+(match[2]==='test'?'speedtest':'models')+'/'+match[1]}
    else if((match=path.match(/^\/api\/codex\/providers\/([^/]+)\/models$/)))path='/api/models/'+match[1];
  }else if(backendMode==='provider-json'&&target==='codex')path=path.replace(/^\/api\/codex\/providers\/([^/]+)\/models$/,'/api/providers/$1/models');
  return api(path,{method:'POST',body:JSON.stringify(data)},target);
}
function busy(button,value){if(button){button.disabled=value;button.classList.toggle('busy',value)}}
async function action(button,fn){busy(button,true);try{await fn()}catch(e){toast(e.message)}finally{busy(button,false)}}
function result(title,output){$('#result-title').textContent=title;$('#result-output').textContent=output||'操作完成';$('#result').showModal()}
function ask(title,description,label='确认继续',danger=false){$('#confirm-title').textContent=title;$('#confirm-description').textContent=description;$('#confirm-accept').textContent=label;$('#confirm-accept').classList.toggle('danger-fill',danger);$('#confirm-dialog').showModal();return new Promise(resolve=>{confirmResolve=resolve})}
function settleConfirm(value){$('#confirm-dialog').close();const resolve=confirmResolve;confirmResolve=null;if(resolve)resolve(value)}
async function canLeave(){if(savingEditor)return false;if(resourceDraft)return await ask('放弃本次修改？','尚未提交的资源设置将被丢弃。','放弃修改');return !dirty||await ask('还有未保存的配置','离开后，本次模型设置的修改将不会保存。','放弃修改')}
function selectedName(){return state?.agents.find(a=>a.id===selected)?.name||selected}
function setNav(open){document.body.classList.toggle('nav-open',open);$('#nav-scrim').hidden=!open;$('#menu').setAttribute('aria-expanded',String(open))}
function updateHeading(){
  const copy={models:['模型工作台','管理模型、服务连接与推理策略。'],providers:['服务连接','为不同的模型服务建立独立、安全的连接。'],mcp:['MCP 服务','为 Agent 连接工具与外部能力。'],prompts:['提示词预设','让可复用的工作方式成为日常。'],skills:['技能中心','管理 Agent 的技能与扩展。'],workbench:['高级工作台','管理同步、代理与原生 CLI 配置。']};
  const text=copy[page];$('#title').innerHTML=esc(page==='models'&&selected!=='codex'?selectedName()+' 工作空间':text[0])+'<span class="heading-dot">.</span>';
  $('#subtitle').textContent=text[1];$('#page-eyebrow').textContent=selectedName().toUpperCase()+' WORKSPACE';$('#crumb').textContent=page==='workbench'&&commandPath.length?groups[commandPath[0]]:text[0];$('#create-label').textContent=pages[page][2]||'添加连接';$('#create').hidden=!pages[page][2];$('#open-model-settings').hidden=page!=='models'||selected!=='codex'||!state.providers.length;
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.page===page&&!(page==='workbench'&&commandPath.length)||Boolean(b.dataset.group&&b.dataset.group===commandPath[0]&&page==='workbench')));
}
function renderAgents(){
  $('#active-agent-label').textContent=selectedName();
  const ordered=[...state.agents].sort((a,b)=>a.id==='codex'?-1:b.id==='codex'?1:0);
  $('#agents').innerHTML=ordered.map(a=>`<button type="button" role="tab" aria-selected="${selected===a.id}" data-agent="${esc(a.id)}" class="${selected===a.id?'selected':''}"><span class="agent-logo ${esc(a.id)}">${logos[a.id]||'A'}</span><span>${esc(a.name)}</span><small>${a.id==='codex'?'完整配置':'基础连接'}</small>${selected===a.id?icon('check'):''}</button>`).join('');
  renderConnectionNav();
}
function loadingMarkup(){return '<div class="skeleton hero-skeleton"></div><div class="skeleton-grid"><div class="skeleton form-skeleton"></div><div class="skeleton form-skeleton"></div></div>'}
async function load(options={}){
  const id=++requestId,target=selected;
  marketSequence++;
  if(marketSearching||page!=='skills'||selected!=='codex'){
    marketRows=[];marketMessage='';
    if(page!=='skills'||selected!=='codex')marketQuery='';
  }
  marketSearching=false;
  resourceListReady=false;skillCapabilities={};resourceFeedback=options.resourceFeedback||null;resourceWriteError=null;
  $('#create').disabled=false;
  if(managedResource())$('#create').hidden=true;
  closeDiagnostics();if(options.preserveReceipt!==true)saveReceipt=null;renderSaveFeedback();
  codexDetail=null;modelFetchSequence++;activeModelFetch=null;modelFetchFeedback={provider:null,status:'idle'};
  backendReadOnly=false;backendMode='modern';runtimeState={status:'checking',info:null};
  $('#model-drawer').close();renderRuntimeStatus();
  $('#error').hidden=true;$('#error').classList.add('error');$('#content').innerHTML=loadingMarkup();
  const current=()=>id===requestId&&selected===target;
  try{
    const runtime=await probeRuntime();if(!current())return;
    runtimeState=runtime;renderRuntimeStatus();
    if(runtime.status==='error')throw new Error(runtime.message);
    const raw=await api('/api/state');if(!current())return;
    const s=normalizeWorkspaceState(raw);state=s;
    $('#connection').textContent='本机配置已连接';$('#connection').classList.remove('error-state');
    $('#provider-count').textContent=s.providers.length;renderAgents();updateHeading();
    if(page==='models'&&selected==='codex'){
      const found=s.providers.find(p=>p.id===modelProvider)||s.providers.find(p=>p.is_current)||s.providers[0];
      modelProvider=found?.id||null;
      if(found){
        let d,mode='modern';
        try{d=await api('/api/codex/providers/'+encodeURIComponent(modelProvider)+'/model')}
        catch(error){
          if(!current())return;
          if(error.status!==404||runtimeState.status!=='legacy')throw error;
          const legacy=await compatibilityModelDetail(found,s.live);d=legacy.detail;mode=legacy.mode;
        }
        if(!current())return;
        backendMode=mode;backendReadOnly=mode!=='modern';codexDetail=d;remoteModels=restoreModelCatalog(d);
        renderCodex();baseline=fingerprint();dirty=false;syncDraft();renderSaveFeedback();
      }else $('#content').innerHTML=tabs('models')+empty('为 Codex 添加第一个连接','连接你的模型服务后，即可在这里选择模型和调整推理参数。');
    }else if(page==='models')renderAgentOverview();
    else if(page==='providers')renderProviders();
    else if(page==='workbench')await loadCommands(id);
    else if(managedResource()){
      $('#create').hidden=true;
      const supported=resourceSupported();
      const r=await api((supported?'/api/codex/':'/api/resources/')+page);
      if(!current())return;
      if(r.ok!==true||!Array.isArray(r.items))throw new Error('资源列表响应无效，请重新读取。');
      items=r.items;skillCapabilities=page==='skills'&&supported?r.capabilities||{}:{};
      resourceWriteError=typeof r.write_error==='string'&&r.write_error||null;
      resourceListReady=true;
      $('#create').hidden=!supported||page==='skills'&&skillCapabilities.install!==true;
      $('#create').disabled=Boolean(resourceWriteError);
      renderCodexResources();
    }else{
      const r=await api('/api/resources/'+page);if(!current())return;items=r.items;renderResources();
    }
    if(!current())return;
    $('#updated').textContent='最近读取 '+new Date().toLocaleTimeString('zh-CN',{hour12:false});hydrateIcons();
    if(backendReadOnly){
      $('#error').classList.remove('error');
      $('#error').textContent=compatibleModelOnly()?'已连接旧版保存接口：可以修改模型名称、获取模型列表并切换连接。连接名称、地址、网站、备注和认证信息无法保存；请更新并重启面板服务，再重新加载页面。':'当前后端未提供可识别的模型保存接口，暂以只读方式展示配置。';
      $('#error').hidden=false;
    }
  }catch(e){
    if(!current())return;
    codexDetail=null;$('#connection').textContent='读取失败';$('#connection').classList.add('error-state');
    $('#content').innerHTML='<div class="empty"><div class="empty-symbol">'+icon('server')+'</div><strong>暂时无法读取配置</strong>请检查服务状态，再点击重新读取。</div>';
    showError(e);
  }
}
function tabs(active){return `<div class="page-tabs" role="tablist" aria-label="配置页面"><button type="button" data-page="models" role="tab" aria-selected="${active==='models'}" class="${active==='models'?'active':''}">${icon('sliders')}模型配置</button><button type="button" data-page="providers" role="tab" aria-selected="${active==='providers'}" class="${active==='providers'?'active':''}">${icon('layers')}服务连接<span class="tab-tag">${state.providers.length}</span></button><button type="button" data-open-group="auth" role="tab" aria-selected="false">${icon('fingerprint')}账号授权</button></div>`}
function hero(){
  const live=state.live,current=state.providers.find(p=>p.is_current),hasFile=Boolean(live?.available),model=hasFile?live.model:current?.model;
  const effort=hasFile?(live.reasoning_effort||'模型默认'):'未读取';
  return `<section class="deployment-card" aria-label="服务器当前模型配置"><div class="deployment-topline"><span><span class="status-dot"></span>${hasFile?'服务器文件配置':'数据库当前选择'}</span><span class="deployment-source">${icon('file')}config.toml</span></div><div class="deployment-main"><div class="deployment-identity"><span class="deployment-logo">${icon('code')}</span><div><div class="deployment-agent">CODEX</div><h2>${esc(model||'尚未选择模型')}</h2><p>${esc(current?.name||'还没有启用的连接')}<span>·</span>${hasFile?'已从服务器读取':'等待读取文件配置'}</p></div></div><div class="deployment-code" aria-hidden="true"><div><i></i><i></i><i></i><span>config.toml</span></div><code><span class="syntax-key">model</span> <span class="syntax-punctuation">=</span> <span class="syntax-string">${esc(JSON.stringify(model||''))}</span><br>${hasFile&&live.reasoning_effort?'<span class="syntax-key">model_reasoning_effort</span> <span class="syntax-punctuation">=</span><br><span class="syntax-string">　'+esc(JSON.stringify(live.reasoning_effort))+'</span>':'<span class="syntax-comment"># 跟随模型默认推理</span>'}</code></div></div><div class="deployment-facts"><div>${icon('bolt')}<span>推理级别</span><strong>${esc(effort)}</strong></div><div>${icon('globe')}<span>API 协议</span><strong>${esc(hasFile?(live.wire_api||'原生默认'):'未读取')}</strong></div><div>${icon('shield')}<span>文件状态</span><strong>${hasFile?'已读取':'未读取'}</strong></div>${diagnosticsSupported()?'<button type="button" data-check-config>检查所选连接 '+icon('shield')+'</button>':''}<button type="button" id="view-live">查看文件字段 ${icon('arrow')}</button></div></section>`;
}
function selectOptions(options,value,defaultLabel='跟随模型默认'){const list=[...options];if(value&&!list.includes(value))list.push(value);return `<option value="">${defaultLabel}</option>`+list.map(v=>`<option value="${esc(v)}" ${v===value?'selected':''}>${esc(v)}</option>`).join('')}
function liveMatch(){const f=codexDetail?.fields,l=codexDetail?.live;return Boolean((runtimeState.status==='legacy'||runtimeCapability('file_readback'))&&l?.available&&codexDetail.is_current&&['model','base_url','reasoning_effort','verbosity','wire_api','provider_key'].every(k=>(f[k]||'')===(l[k]||'')))}
function renderCodex(){
  const f=codexDetail.fields,match=liveMatch();
  $('#content').innerHTML=hero()+`<div class="panel-grid"><section class="model-library" aria-labelledby="library-title"><div class="section-heading"><div><h2 id="library-title">模型目录<span id="catalog-count" class="count-pill">0</span></h2><p>从已配置的模型开始，按需发现更多模型。</p></div><button type="button" class="secondary compact" id="sync-catalog">${icon('refresh')}同步模型</button></div><div class="library-tools"><div id="catalog-filters" class="catalog-filters" role="tablist" aria-label="模型来源"></div><div class="library-search">${icon('search')}<input id="model-search" placeholder="搜索模型…" value="${esc(libraryQuery)}" aria-label="搜索模型目录" autocomplete="off"></div></div><div id="catalog-fetch-feedback" hidden></div><div id="model-catalog" class="model-catalog"></div><div class="library-bottom"><span id="catalog-summary"></span><span>${icon('shield')}凭据不会出现在模型目录中</span></div><section class="workflow-note"><span class="workflow-icon">${icon('rocket')}</span><div><h3>模型与连接如何协作？</h3><p>同步模型列表不会切换连接。选择模型后，先检查参数，再保存或启用配置。</p></div><button type="button" class="icon-button" data-open-model aria-label="打开模型配置">${icon('arrow')}</button></section></section><aside class="inspector" aria-label="所选连接详情"><section class="inspector-card"><div class="inspector-heading"><h2>连接详情</h2><button type="button" class="icon-button" data-provider-settings="${esc(modelProvider)}" aria-label="连接高级设置">${icon('sliders')}</button></div><label class="inspector-label" for="model-provider">当前编辑的连接</label><select id="model-provider" class="inspector-select">${state.providers.map(p=>`<option value="${esc(p.id)}" ${p.id===modelProvider?'selected':''}>${esc(p.name)}${p.is_current?' · 当前选择':''}</option>`).join('')}</select><div class="inspector-status"><span class="status-dot ${match?'':'neutral'}"></span>${match?'与服务器文件配置一致':codexDetail.is_current?'数据库当前选择，文件尚未核对':'独立配置，尚未启用'}</div><dl class="connection-properties"><div><dt>API 协议</dt><dd>${esc(f.wire_api||'原生默认')}</dd></div><div><dt>认证凭据</dt><dd>${f.credential_status_known===false?'未读取':f.has_key?'已保存':'使用原生认证'}</dd></div><div><dt>Agent</dt><dd>Codex</dd></div></dl><div class="endpoint-label">${icon('globe')}API ENDPOINT</div><div class="endpoint-box">${esc(f.base_url||'使用官方默认地址')}</div><button type="button" class="text-button" data-edit-connection="${esc(modelProvider)}">${icon('sliders')}编辑连接信息</button><button type="button" class="test-connection" data-provider="test" data-id="${esc(modelProvider)}">${icon('activity')}测试当前连接${icon('arrow')}</button></section><section class="inspector-card preview-card"><div class="inspector-heading"><h2>配置快照</h2><span class="preview-badge" id="preview-state">已保存</span></div><div class="preview-filename">${icon('file')}config.toml<button type="button" id="copy-preview" class="icon-button" aria-label="复制不含密钥的配置预览">${icon('copy')}</button></div><pre id="stored-preview" class="code-view"></pre><div class="inspector-caption">${icon('shield')}仅展示模型相关字段，不包含密钥。</div></section><div class="codex-focus"><span class="focus-logo">${icon('code')}</span><div><strong>从 Codex 开始</strong><p>其他 Agent 已预留工作空间，专属体验逐步完善。</p></div></div></aside></div>`;
  renderCatalog();renderModelDrawer();renderConnectionNav();renderModelFetchFeedback();
}
function connectionMetadataSupported(){return backendMode==='modern'&&runtimeCapability('connection_metadata')&&codexDetail?.connection_metadata===true}
function connectionAuthSupported(){return backendMode==='modern'&&(runtimeState.status==='legacy'||runtimeCapability('connection_auth'))}
function codexValues(){const form=$('#model-form'),f=new FormData(form),saved=codexDetail?.fields||{},limited=!connectionAuthSupported();return {...(connectionMetadataSupported()?{name:String(f.get('name')||'').trim(),website_url:String(f.get('website_url')||'').trim(),notes:String(f.get('notes')||'')}:{}),model:String(f.get('model')||'').trim(),base_url:limited?saved.base_url||'':String(f.get('base_url')||'').trim(),wire_api:limited?saved.wire_api||'':String(f.get('wire_api')||''),api_key:limited?'':String(f.get('api_key')||''),reasoning_effort:compatibleModelOnly()?saved.reasoning_effort||'':String(f.get('reasoning_effort')||''),verbosity:compatibleModelOnly()?saved.verbosity||'':String(f.get('verbosity')||'')}}
function fingerprint(){return JSON.stringify(codexValues())}
function previewText(v){const lines=['# Codex · 表单配置预览',`model = ${JSON.stringify(v.model)}`];if(v.reasoning_effort)lines.push(`model_reasoning_effort = ${JSON.stringify(v.reasoning_effort)}`);if(v.verbosity)lines.push(`model_verbosity = ${JSON.stringify(v.verbosity)}`);const provider=codexDetail?.fields.provider_key||(v.base_url?'custom':'');if(provider){lines.push(`model_provider = ${JSON.stringify(provider)}`,'',`[model_providers.${JSON.stringify(provider)}]`);if(v.base_url)lines.push(`base_url = ${JSON.stringify(v.base_url)}`);if(v.wire_api)lines.push(`wire_api = ${JSON.stringify(v.wire_api)}`)}lines.push('','# 其他原生配置与认证凭据保留');return lines.join('\n')}
function syncDraft(){
  if(!$('#model-form')||!codexDetail)return;
  const values=codexValues();dirty=JSON.stringify(values)!==baseline;
  $('#draft-status').innerHTML=icon(dirty?'clock':'check')+(!modelEditingSupported()?'只读预览：后端待加载':dirty?'有未保存的更改':compatibleModelOnly()?'可修改并保存模型名称':'与已保存配置一致');$('#draft-status').classList.toggle('dirty',dirty);
  const pending=!dirty&&pendingApplyRevision();
  const retry=pending&&runtimeCapability('file_readback')&&!saveReceipt.stale;
  const blocked=saveReceipt?.stale||!modelEditingSupported()||pending&&!retry;
  $('#apply-model').innerHTML=icon(retry?'refresh':'check')+(retry?'重试应用':codexDetail.is_current?'保存并应用':'保存并启用');
  $('#apply-model').disabled=Boolean(blocked||(!dirty&&!retry&&liveMatch()));$('#reset-model').disabled=!dirty;if($('#save-draft'))$('#save-draft').disabled=Boolean(blocked||!dirty);
  $('#effort-value').textContent=compatibleModelOnly()?'当前接口暂不支持编辑':values.reasoning_effort||'模型默认';
  document.querySelectorAll('[data-effort]').forEach(el=>{const active=el.dataset.effort===values.reasoning_effort;el.classList.toggle('active',active);el.setAttribute('aria-pressed',String(active))});
  const preview=previewText(values).split('\n').map((line,i)=>{let content=esc(line);if(line.startsWith('#'))content=`<span class="code-comment">${content}</span>`;else if(line.includes(' = ')){const k=line.indexOf(' = ');content=`<span class="code-key">${esc(line.slice(0,k))}</span> = <span class="code-value">${esc(line.slice(k+3))}</span>`}return `<span class="code-line"><span class="code-number">${i+1}</span>${content||' '}</span>`}).join('');
  $('#config-preview').innerHTML=preview;if($('#stored-preview'))$('#stored-preview').innerHTML=preview;if($('#preview-state')){$('#preview-state').textContent=dirty?'未保存预览':'已保存';$('#preview-state').classList.toggle('dirty',dirty)}
  let original={};try{original=JSON.parse(baseline||'{}')}catch{}
  const labels={name:'连接名称',website_url:'网站',notes:'备注',model:'模型名称',base_url:'API 地址',wire_api:'API 协议',api_key:'认证密钥',reasoning_effort:'推理级别',verbosity:'详细程度'};
  const changed=Object.keys(labels).filter(k=>(values[k]||'')!==(original[k]||''));$('#change-count').hidden=!changed.length;$('#change-count').textContent=changed.length;
  $('#changes-summary').innerHTML=changed.length?changed.map(k=>`<div><span>${esc(labels[k])}</span><strong>${k==='api_key'?'已更新，预览已隐藏':esc(values[k]||'模型默认')}</strong></div>`).join(''):'<p>'+icon('check')+'还没有配置变更</p>';
}
function overview(){const current=state.providers.find(p=>p.is_current);return `<div class="overview"><div class="stat"><div class="stat-label">服务连接</div><div class="stat-value">${state.providers.length}<span style="font-size:11px;font-weight:400;color:var(--muted);margin-left:8px">个</span></div></div><div class="stat"><div class="stat-label">当前启用</div><div class="stat-value name">${esc(current?.name||'尚未选择')}</div><div class="stat-note">${esc(selectedName())} · 独立配置</div></div><div class="stat"><div class="stat-label">已配置模型</div><div class="stat-value name">${esc(current?.model||'使用原生默认值')}</div><div class="stat-note">以实际服务器配置文件为准</div></div></div>`}
function toolbar(title,count){return `<div class="toolbar"><h2>${esc(title)}<span class="count-pill">${count}</span></h2><input class="search" id="search" placeholder="搜索名称、模型或地址…" aria-label="搜索资源"></div>`}
function empty(title,description){return `<div class="empty"><div class="empty-symbol">${icon('spark')}</div><strong>${esc(title)}</strong>${esc(description)}<br><button type="button" class="primary" data-create>${icon('plus')}${esc(pages[page][2]||'添加连接')}</button></div>`}
function renderProviders(){const cards=state.providers.map(p=>`<article class="card ${p.is_current?'current':''}" data-search="${esc([p.name,p.id,p.base_url,p.model].join(' ').toLowerCase())}"><div class="card-top"><div class="provider-icon">${esc(p.name.slice(0,1).toUpperCase())}</div><div><h3>${esc(p.name)}</h3><div class="card-id">${esc(p.id)}</div></div>${p.is_current?'<span class="badge">当前启用</span>':''}</div><div class="kv"><span>ENDPOINT</span><code title="${esc(p.base_url)}">${esc(p.base_url||'官方登录 / 原生配置')}</code></div><div class="kv"><span>MODEL</span><code>${esc(p.model||'使用原生默认模型')}</code></div>${p.notes?`<div class="card-note">${esc(p.notes)}</div>`:''}<div class="card-actions"><button type="button" ${selected==='codex'?`data-configure="${esc(p.id)}"`:`data-edit="${esc(p.id)}"`}>${selected==='codex'?'配置模型':'编辑配置'}</button>${selected==='codex'?`<button type="button" data-edit-connection="${esc(p.id)}">编辑连接</button>`:''}${selected==='codex'?`<button type="button" data-push-models="${esc(p.id)}">并入 /model</button>`:''}<button type="button" data-provider="test" data-id="${esc(p.id)}">测速</button><button type="button" data-delete="${esc(p.id)}" class="danger">删除</button>${!p.is_current?`<button type="button" class="activate" data-provider="switch" data-id="${esc(p.id)}">启用 ${icon('arrow')}</button>`:''}</div></article>`).join('');$('#content').innerHTML=tabs('providers')+overview()+toolbar('全部连接',state.providers.length)+`<div class="cards">${cards||empty('添加第一个服务连接','使用 API Key 或原生 JSON 配置接入模型服务。')}</div><div class="hint">${icon('info')}每个 Agent 独立管理连接。切换会更新服务器配置；更多诊断功能保留在高级工作台中。</div>`}
function renderAgentOverview(){$('#content').innerHTML=tabs('models')+`<section class="agent-welcome"><div class="agent-logo ${esc(selected)}">${logos[selected]}</div><span class="pill priority">基础连接已支持 · 专属体验逐步完善</span><h2>${esc(selectedName())}，也有自己的工作空间。</h2><p>当前版本优先完善 Codex 的模型配置。你现在可以管理 ${esc(selectedName())} 的服务连接，或通过高级配置使用已有的 cc-switch 功能。</p><div class="roadmap-steps"><div><span class="step-no">01</span><strong>服务连接管理</strong><p>已支持独立的新增、编辑和切换。</p></div><div><span class="step-no">02</span><strong>专属模型配置</strong><p>沿用统一布局，后续按 Agent 特性完善。</p></div><div><span class="step-no">03</span><strong>工具与扩展</strong><p>MCP、提示词、技能可从高级入口管理。</p></div></div><div class="inline-options"><button type="button" class="primary" data-page="providers">管理服务连接 ${icon('arrow')}</button><button type="button" data-agent="codex">返回 Codex 工作台</button></div></section>`}

function resourceEnabled(r){return Boolean(r['enabled_'+selected.replaceAll('-','')])}
const skillActions={enable:'为 Codex 启用',disable:'为 Codex 停用',sync:'同步 Codex 技能',install:'安装技能',discover:'发现技能',update:'更新共享安装',uninstall:'卸载共享安装'};
function skillButton(action,id=''){
  if(!resourceSupported()||skillCapabilities[action]!==true)return '';
  return `<button type="button" data-skill-action="${action}" data-id="${esc(id)}"${action==='uninstall'?' class="danger"':''}${resourceWriteError&&action!=='discover'?' disabled':''}>${skillActions[action]}</button>`;
}
function marketAvailable(){
  return page==='skills'&&resourceListReady&&resourceSupported()&&skillCapabilities.marketplace===true;
}
function marketMarkup(){
  return `<section class="skill-market" aria-labelledby="skill-market-title">
    <div class="skill-market-heading"><h2 id="skill-market-title">技能市场</h2><a href="https://skills.sh/" target="_blank" rel="noreferrer">skills.sh ↗</a></div>
    <form id="skill-market-form" role="search" aria-label="搜索技能市场">
      <div class="skill-market-field">${icon('search')}<input id="skill-market-query" type="search" aria-label="搜索 skills.sh 技能" placeholder="搜索 skills.sh 技能…" maxlength="100" required value="${esc(marketQuery)}"></div>
      <button type="submit" class="primary">搜索</button>
    </form>
    <p id="skill-market-status" role="status" tabindex="-1"></p><ul id="skill-market-results" aria-label="技能搜索结果"></ul>
  </section>`;
}
function marketDirectory(skill){
  return items.find(row=>row.directory===skill.skillId);
}
function renderMarketResults(){
  if(!marketAvailable())return;
  const list=$('#skill-market-results');
  $('#skill-market-query').disabled=marketInstalling;
  $('#skill-market-form button[type="submit"]').disabled=marketInstalling;
  $('#skill-market-status').textContent=marketMessage;
  list.setAttribute('aria-busy',String(marketSearching));
  list.innerHTML=marketRows.map(skill=>{
    const directory=marketDirectory(skill);
    let label='';
    if(directory)label=directory.source?.toLowerCase()===skill.source.toLowerCase()?'已安装':'同名目录已占用';
    else if(skillCapabilities.install!==true||skillCapabilities.enable!==true||resourceWriteError)label='当前无法安装';
    const action=label?`<span class="skill-market-state">${esc(label)}</span>`:
      `<button type="button" data-market-source="${esc(skill.source)}" data-market-install="${esc(skill.skillId)}" aria-label="安装 ${esc(skill.name)}"${marketInstalling?' disabled':''}>安装</button>`;
    const link='https://skills.sh/'+skill.source.split('/').map(encodeURIComponent).join('/')+'/'+encodeURIComponent(skill.skillId);
    const count=Number.isSafeInteger(skill.installs)?`<span>安装 ${skill.installs.toLocaleString('zh-CN')} 次</span>`:'';
    return `<li><div class="skill-market-info"><a href="${esc(link)}" target="_blank" rel="noreferrer">${esc(skill.name)}</a><div class="skill-market-meta"><code>${esc(skill.source)} · ${esc(skill.skillId)}</code>${count}</div></div>${action}</li>`;
  }).join('');
}
function editMarketQuery(value){
  marketSequence++;marketQuery=value;marketRows=[];marketMessage='';marketSearching=false;
  renderMarketResults();
}
async function searchSkillMarket(){
  if(!marketAvailable()||marketInstalling)return;
  const query=$('#skill-market-query').value.trim(),sequence=++marketSequence;
  marketQuery=query;marketRows=[];marketSearching=Array.from(query).length>=2;
  marketMessage=marketSearching?'正在搜索 skills.sh…':'请输入至少 2 个字符的关键词。';
  renderMarketResults();
  if(!marketSearching)return;
  try{
    const response=await api('/api/codex/skills/marketplace?q='+encodeURIComponent(query));
    if(sequence!==marketSequence)return;
    if(!Array.isArray(response.items)||!response.items.every(row=>row&&['source','skillId','name'].every(key=>typeof row[key]==='string'&&row[key].length)))throw new Error('市场返回了无效的搜索结果。');
    marketRows=response.items;
    marketMessage=marketRows.length?`找到 ${marketRows.length} 个匹配技能`:`没有找到与“${query}”匹配的技能。`;
  }catch(error){
    if(sequence!==marketSequence)return;
    marketMessage=`搜索失败：${error.message}`;
  }finally{
    if(sequence===marketSequence){marketSearching=false;renderMarketResults()}
  }
}
async function installMarketSkill(source,skillId){
  if(!marketAvailable()||resourceBusy||resourceWriteError||skillCapabilities.install!==true||skillCapabilities.enable!==true)return;
  const skill=marketRows.find(row=>row.source===source&&row.skillId===skillId);
  if(!skill||marketDirectory(skill))return;
  const current=requestId,sequence=marketSequence;
  const confirmed=await ask('安装市场技能？',`${skill.name}\nGitHub 仓库：${source}\n技能：${skillId}\n将安装到服务器的共享技能库，并为 Codex 启用。`,'确认安装');
  if(!confirmed||current!==requestId||sequence!==marketSequence||resourceBusy)return;
  resourceBusy=true;marketInstalling=true;marketMessage=`正在安装 ${skill.name}…`;
  renderMarketResults();
  try{
    const response=await post('/api/codex/skills/marketplace/install',{source,skillId,name:skill.name});
    if(current!==requestId)return;
    if(response.ok!==true||response.stage!=='verified')throw new Error('未能核对安装结果，请刷新技能列表。');
    marketMessage=response.message||`已安装 ${skill.name}。`;
    await load();
    if(marketAvailable())$('#skill-market-status').focus();
  }catch(error){
    if(current===requestId)marketMessage=`安装失败：${error.message}`;
  }finally{
    resourceBusy=false;marketInstalling=false;renderMarketResults();
  }
}
function renderCodexResources(){
  const mcp=page==='mcp',supported=resourceSupported();
  const fileStates=mcp?{matched:'服务器文件一致',mismatch:'服务器文件有差异'}:{present:'Codex 目录已找到技能',absent:'Codex 目录中没有此技能'};
  const cards=items.map(r=>{
    const fileState=supported?fileStates[mcp?r.sync_status:r.live_status]:null;
    const enabled=Boolean(r.enabled_codex);
    const description=r.description?`<p class="card-note">${esc(r.description)}</p>`:'';
    const sourceStatus={absent:'共享安装目录缺失',unverified:'共享安装文件待核对'};
    const source=mcp?'':`<div class="kv"><span>安装来源</span><code>${esc(r.source?(r.source+(r.branch?' · '+r.branch:'')):'本地或来源未知')}</code>${sourceStatus[r.source_status]?`<p class="card-note">${sourceStatus[r.source_status]}</p>`:''}</div>`;
    let actions='';
    if(supported){
      const disabled=resourceWriteError?' disabled':'';
      if(mcp)actions=`<button type="button" data-resource-edit="${esc(r.id)}"${disabled}>编辑</button>`+(r.sync_status==='matched'&&resourceFeedback?.retryId!==r.id?'':`<button type="button" data-mcp-sync="${esc(r.id)}"${disabled}>重试同步</button>`);
      else actions=skillButton(enabled?'disable':'enable',r.id)+(r.source?skillButton('update',r.id):'')+skillButton('uninstall',r.id);
    }
    return `<article class="card" data-search="${esc([r.name,r.id,r.directory,r.description,r.source].join(' ').toLowerCase())}"><div class="card-top"><div class="provider-icon">${icon(mcp?'code':'layers')}</div><div><h3>${esc(r.name||r.directory||r.id)}</h3><div class="card-id">${esc(mcp?r.id:r.directory||r.id)}</div></div></div><div class="resource-states">${mcp?'':'<span class="pill">已安装</span>'}<span class="pill ${enabled?'priority':''}">Codex ${enabled?'已启用':'未启用'}</span></div>${description}${source}<p class="card-note">${esc(fileState||'文件状态待核对')}</p>${actions?`<div class="card-actions">${actions}</div>`:''}</article>`;
  }).join('');
  const notice=resourceFeedback?`<p class="notice" role="status">${esc(resourceFeedback.message||resourceFeedback)}</p>`:'';
  const compat=resourceWriteError?`<p class="notice error" role="alert">${esc(resourceWriteError)}</p>`:supported?'':'<p class="notice">当前服务支持查看已保存的资源。更新并重启面板服务后可编辑并核对文件。</p>';
  const buttons=mcp?'':skillButton('discover')+skillButton('sync');
  const blank=`<div class="empty"><strong>${mcp?'还没有 MCP 服务':'还没有已安装技能'}</strong></div>`;
  $('#content').innerHTML=(marketAvailable()?marketMarkup():'')+toolbar(mcp?'已保存的 MCP 服务':'已安装技能',items.length)+notice+compat+(buttons?`<div class="resource-toolbar">${buttons}</div>`:'')+`<div class="cards">${cards||blank}</div>`;
  renderMarketResults();
}
function openCodexMcp(id){
  if(resourceWriteError||!resourceListReady||!resourceSupported()||page!=='mcp')return;
  const r=id?items.find(item=>item.id===id):{};
  if(!r)return;
  const markup=`<div class="form-row"><div>${field('id','服务 ID',r.id||'','text',id?'required readonly':'required')}</div><div>${field('name','名称',r.name||'','text','required')}</div></div>`+
    field('description','描述',r.description||'')+area('config','服务配置 JSON',r.server_config?JSON.stringify(r.server_config,null,2):'',9)+
    '<p class="form-hint">服务配置由各 Agent 共享。保留密钥占位符可沿用已保存的值。</p>'+
    `<label class="resource-toggle"><input type="checkbox" name="enabled_codex" ${r.enabled_codex?'checked':''}> 为 Codex 启用</label>`;
  openEditor(id?'编辑 MCP 服务':'新增 MCP 服务',markup,{kind:'codex-mcp',id});
  $('#save').textContent='保存并同步';
}
function mcpFeedback(r,id){
  if(r.ok!==true||r.saved!==true||typeof r.synced!=='boolean')throw new Error('服务返回的保存状态无效，请重新读取并核对配置。');
  if(r.synced&&r.sync_status==='matched')return '已保存，已核对 Codex 配置文件。';
  return {message:r.message||'已保存，文件尚未同步。可重试同步。',retryId:id};
}
async function closeResourceEditor(){
  if(savingEditor)return;
  if(resourceDraft&&!await ask('放弃本次修改？','尚未提交的资源设置将被丢弃。','放弃修改'))return;
  resourceDraft=false;draftChanged();$('#editor').close();
}
async function saveCodexMcp(data){
  if(resourceWriteError)throw new Error(resourceWriteError);
  if(!resourceListReady||!resourceSupported()||page!=='mcp')throw new Error('当前服务不支持保存 MCP 配置。');
  let config;
  try{config=JSON.parse(data.config)}catch{throw new Error('服务配置需要有效的 JSON 对象。')}
  if(!config||typeof config!=='object'||Array.isArray(config))throw new Error('服务配置需要有效的 JSON 对象。');
  const payload={id:data.id,name:data.name,description:data.description,config,enabled_codex:data.enabled_codex==='on',create:!editor.id};
  const response=await api('/api/codex/mcp',{method:'PUT',body:JSON.stringify(payload)});
  const feedback=mcpFeedback(response,data.id);
  resourceDraft=false;$('#editor').close();
  await load({resourceFeedback:feedback});
}
async function retryMcp(id){
  if(resourceWriteError||resourceBusy||!resourceListReady||!resourceSupported()||page!=='mcp'||!items.some(r=>r.id===id))return;
  const current=requestId;resourceBusy=true;
  try{
    const response=await post('/api/codex/mcp/sync',{id});
    if(requestId===current)await load({resourceFeedback:mcpFeedback(response,id)});
  }finally{resourceBusy=false}
}
function skillEditor(action){
  if(resourceWriteError&&action!=='discover')return;
  if(!resourceSupported()||page!=='skills'||skillCapabilities[action]!==true)return;
  const install=action==='install';
  const input=install?field('spec','技能来源','','text','required placeholder="owner/repo:directory" autocomplete="off"'):field('spec','搜索已配置仓库（可选）');
  openEditor(skillActions[action],input+(install?'<p class="form-hint">技能将安装到服务器的共享技能库，并按 Codex 安装命令启用。</p>':''),{kind:'codex-skill',action});
  $('#save').textContent=install?'确认安装':'搜索';
}
async function runSkill(action,payload={},fromEditor=false){
  if(resourceWriteError&&action!=='discover')throw new Error(resourceWriteError);
  if(resourceBusy||!resourceListReady||!resourceSupported()||page!=='skills'||skillCapabilities[action]!==true)return;
  const item=items.find(r=>r.id===payload.spec);
  const current=requestId;
  if(['enable','disable','update','uninstall'].includes(action)&&!item)return;
  if(['update','uninstall'].includes(action)){
    const scope=[...(item.enabled_codex?['Codex']:[]),...(item.other_apps||[])].join('、')||'无已启用的 Agent';
    const details=`${item.name} · ${item.source||'本地或来源未知'}\n${action==='uninstall'?'将移除服务器上的共享安装':'将更新服务器上的共享安装'}。涉及的工作空间：${scope}。`;
    if(!await ask(skillActions[action]+'？',details,skillActions[action],action==='uninstall'))return;
  }
  if(current!==requestId)return;
  resourceBusy=true;
  try{
    const r=await post('/api/codex/skills/'+action,payload);
    if(current!==requestId)return;
    if(r.ok!==true||!['verified','completed'].includes(r.stage))throw new Error('无法确认命令结果，请重新读取技能状态。');
    if(fromEditor){resourceDraft=false;$('#editor').close()}
    if(action==='discover')result('发现技能',r.output||'未发现匹配的技能。');
    else await load({resourceFeedback:r.message||(r.stage==='verified'?'已核对技能状态。':'命令已完成，请核对技能状态。')});
  }catch(error){
    if(current!==requestId)return;
    if(fromEditor)throw error;
    await load({resourceFeedback:error.message});
  }finally{resourceBusy=false}
}
function renderResources(){const isMcp=page==='mcp',isPrompt=page==='prompts';$('#content').innerHTML=toolbar(isMcp?'共享 MCP 服务':isPrompt?'当前 Agent 的提示词':'已安装技能',items.length)+`<div class="cards">${items.map(r=>`<article class="card" data-search="${esc([r.name,r.id,r.description].join(' ').toLowerCase())}"><div class="card-top"><div class="provider-icon">${isMcp?'⌘':isPrompt?'▤':'✧'}</div><div><h3>${esc(r.name)}</h3><div class="card-id">${esc(r.id)}</div></div>${(isPrompt?r.enabled:resourceEnabled(r))?'<span class="badge">已启用</span>':''}</div><div class="resource-content">${esc(r.description||r.content?.slice(0,220)||(isMcp?JSON.stringify(r.server_config,null,2):r.directory)||'暂无描述')}</div><div class="card-actions">${page!=='skills'?`<button data-resource-edit="${esc(r.id)}">编辑</button>`:''}<button data-resource-action="${isPrompt?(r.enabled?'deactivate':'activate'):(resourceEnabled(r)?'disable':'enable')}" data-id="${esc(r.id)}">${(isPrompt?r.enabled:resourceEnabled(r))?'停用':'启用'}</button>${isPrompt||isMcp?`<button data-resource-action="delete" data-id="${esc(r.id)}" class="danger">删除</button>`:`<button data-resource-action="info" data-id="${esc(r.id)}">详情</button>`}</div></article>`).join('')||empty('这里还没有配置','添加配置，让你的 Agent 工作得更顺手。')}</div><div class="hint">ⓘ ${isMcp?'MCP 为跨 Agent 共享资源，在编辑器中选择需要启用的 Agent。':isPrompt?'激活提示词会写入当前 Agent 的提示词文件。':'技能仓库、发现、安装与更新均可在 Skills 工作台中管理。'} <button data-open-group="${esc(page)}" style="border:0;background:none;color:var(--accent);padding:0;font-size:11px">更多功能 ↗</button></div>`}
function field(name,label,value='',type='text',extra=''){return `<label for="f-${esc(name)}">${esc(label)}</label><input id="f-${esc(name)}" name="${esc(name)}" type="${type}" value="${esc(value)}" ${extra}>`}
function area(name,label,value,rows=10){return `<label for="f-${esc(name)}">${esc(label)}</label><textarea id="f-${esc(name)}" name="${esc(name)}" rows="${rows}" spellcheck="false">${esc(value)}</textarea>`}
function openEditor(title,html,meta){resourceDraft=false;editor={...meta,app:selected};$('#editor-title').textContent=title;$('#editor-fields').innerHTML=html;$('#editor-error').hidden=true;$('#save').textContent=editor.quickAdd?'检测并添加':'保存连接';$('#editor').showModal()}
async function providerEditor(id){const target=selected;let p=id?await api('/api/providers/'+encodeURIComponent(id)):{name:'',notes:'',website_url:'',config:{}};if(target!==selected)return;const quickAdd=!id&&selected==='codex'&&runtimeCapability('connection_validation');editorReceipt=null;editorModels=[];editorValidationSeq++;const quick=quickAdd?`<div class="form-row"><div>${field('base_url','API 基础地址','','url','placeholder="https://api.example.com/v1"')}</div><div>${field('api_key','API Key','','password','autocomplete="new-password"')}</div></div><div class="form-row"><div>${field('model','模型 ID','','text','required list="codex-draft-models" autocomplete="off"')}<datalist id="codex-draft-models"></datalist></div><div><label for="f-wire_api">API 协议</label><select name="wire_api" id="f-wire_api"><option value="responses">Responses</option><option value="chat">Chat Completions</option><option value="anthropic">Anthropic Messages</option></select></div></div><div class="draft-actions"><button type="button" id="fetch-draft-models">获取模型</button><span>模型请求检测会调用所选模型 API 一次。</span></div><div id="draft-status" class="notice" role="status" hidden></div>`:'';const legacyHint=!id&&selected==='codex'&&!quickAdd?'当前服务未提供新增前连接检测；更新并重启面板后可使用 Codex 模型获取与检测。':'';openEditor(id?'编辑供应商':'新增供应商',field('name','显示名称',p.name,'text','required')+(id?'':quick||`<div class="form-row"><div>${field('base_url','API 地址','','url','placeholder="https://api.example.com/v1"')}</div><div>${field('api_key','API Key','','password','autocomplete="new-password"')}</div></div><div class="form-row"><div>${field('model','默认模型')}</div><div><label for="f-wire_api">API 格式</label><select name="wire_api" id="f-wire_api"><option value="">Agent 默认格式</option>${(selected==='codex'?['responses','chat','anthropic']:selected==='claude'?['anthropic','openai_chat','openai_responses','gemini_native']:[]).map(v=>`<option>${v}</option>`).join('')}</select></div></div>` )+'<details class="advanced-config"><summary>高级配置 · 原生 JSON</summary>'+area('config',id?'完整配置 JSON（密钥占位符保持原值）':'高级配置 JSON（填写后优先使用，支持所有 Agent）',id?JSON.stringify(p.config,null,2):'',id?14:5)+'</details>'+`<p class="form-hint">${id?'保留 •••••••• 可保留原密钥。编辑前自动备份数据库；当前供应商保存后会尝试刷新生效配置。':quickAdd?'获取模型失败时仍可手动填写模型 ID。添加前检测只说明本次所选模型请求通过。':legacyHint||'Claude / Codex / Gemini 可使用上方快捷字段；其他 Agent 请填写 cc-switch 原生 settings_config JSON。'}</p>`+field('website_url','网站',p.website_url||'','url')+field('notes','备注',p.notes||''),{kind:'provider',id,quickAdd})}
function draftValues(){const form=$('#editor-form'),data=Object.fromEntries(new FormData(form));return {name:data.name||'',base_url:data.base_url||'',api_key:data.api_key||'',wire_api:data.wire_api||'responses',model:data.model||'',website_url:data.website_url||'',notes:data.notes||''}}
function draftChanged(){editorReceipt=null;editorValidationSeq++;const status=$('#draft-status');if(status){status.hidden=true;status.textContent=''}}
async function fetchDraftModels(){const seq=++editorValidationSeq,values=draftValues(),status=$('#draft-status');editorReceipt=null;status.hidden=false;status.textContent='正在获取模型目录…';try{const result=await api('/api/codex/connections/models',{method:'POST',body:JSON.stringify(values)});if(seq!==editorValidationSeq||!$('#editor').open||editor.app!==selected)return;editorModels=result.models||[];$('#codex-draft-models').innerHTML=editorModels.map(model=>`<option value="${esc(model)}"></option>`).join('');status.textContent=editorModels.length?`获取到 ${editorModels.length} 个模型；也可以手动输入模型 ID。`:'服务未返回模型目录，请手动填写模型 ID。'}catch(error){if(seq!==editorValidationSeq||!$('#editor').open)return;editorModels=[];status.textContent='获取模型失败，请检查地址与凭据，或手动填写模型 ID。'}}
async function validateDraft(values){const seq=editorValidationSeq;const result=await api('/api/codex/connections/validate',{method:'POST',body:JSON.stringify({...values,models:editorModels})});if(seq!==editorValidationSeq||JSON.stringify(values)!==JSON.stringify(draftValues()))throw new Error('连接字段已变化，请重新检测');editorReceipt=result.receipt;return result}
function resourceEditor(id){if(managedResource()){if(page==='mcp')openCodexMcp(id);return}const r=items.find(x=>x.id===id)||{};const mcp=page==='mcp';openEditor(id?'编辑'+(mcp?' MCP 服务':'提示词'):'新增'+(mcp?' MCP 服务':'提示词'),`<div class="form-row"><div>${field('id','唯一标识',r.id||'','text',`required ${id?'readonly':''} pattern="[a-zA-Z0-9_.:/-]+"`)}</div><div>${field('name','名称',r.name||'','text','required')}</div></div>`+field('description','描述',r.description||'')+(mcp?area('config','MCP 服务配置 JSON',JSON.stringify(r.server_config||{command:'npx',args:['-y','@modelcontextprotocol/server-filesystem','/path/to/workspace']},null,2))+`<label>为以下 Agent 启用</label><div class="checks">${state.agents.filter(a=>a.id!=='open-claw').map(a=>`<label><input type="checkbox" name="apps" value="${esc(a.id)}" ${r['enabled_'+a.id.replaceAll('-','')]?'checked':''}>${esc(a.name)}</label>`).join('')}</div><p class="form-hint">OpenClaw 的原生 MCP 配置请使用配置工作台。密钥占位符保持原值。</p>`:area('content','提示词内容',r.content||'',15)),{kind:page,id})}
const scopeLabels={read_only:'只读',agent:'仅当前 Agent',shared:'共享，可能影响多个 Agent',unknown:'范围未知'};
function commandIntent(){
  const command=commandPath.join('/'),scope=commandInfo?.scope||'unknown';
  if(command==='skills/list')return {title:'查看已安装技能？',label:'查询技能',description:'只读查询已安装技能，不会修改配置。',scope:'read_only'};
  if(selected==='codex'&&command==='skills/disable')return {title:'仅为 Codex 停用技能？',label:'为 Codex 停用',description:'仅为 Codex 停用目标技能，保留共享安装和其他 Agent 的启用状态。',scope:'agent',skill:true};
  if(selected==='codex'&&command==='skills/uninstall')return {title:'卸载共享技能？',label:'卸载共享安装',description:'移除目标技能的共享安装。正在使用它的 Agent 都可能受影响。',scope:'shared',skill:true,shared:true};
  if(selected==='codex'&&command==='skills/install')return {title:'安装共享技能？',label:'安装技能',description:'将技能安装到服务器共享技能库（共享安装），并为 Codex 启用。',scope:'shared'};
  if(selected==='codex'&&command==='skills/update')return {title:'更新共享技能？',label:'更新技能',description:'更新服务器上的共享技能安装。正在使用它的 Agent 都可能受影响。',scope:'shared',skill:true,skillOptional:true,shared:true,allTarget:'全部可更新技能'};
  if(selected==='codex'&&command==='skills/enable')return {title:'为 Codex 启用技能？',label:'为 Codex 启用',description:'仅为 Codex 启用目标技能，不改变其他 Agent 的启用状态。',scope:'agent',skill:true};
  if(selected==='codex'&&command==='skills/sync')return {title:'同步 Codex 技能？',label:'同步技能',description:'将已启用的技能同步到 Codex 技能目录。',scope:'agent',skill:true,skillOptional:true,allTarget:'全部已启用技能'};
  if(selected==='codex'&&command==='skills/set-apps')return {title:'替换技能的 Agent 范围？',label:'替换 Agent 范围',description:'替换目标技能在各 Agent 的启用范围，可能影响多个 Agent。',scope:'shared',skill:true,shared:true};
  if(scope==='read_only')return {title:'执行只读命令？',label:'执行 '+commandPath.at(-1),description:'只读查询，不会修改配置。',scope};
  if(scope==='agent')return {title:'执行当前 Agent 的写命令？',label:'执行 '+commandPath.at(-1),description:'此命令会修改当前 Agent 的配置。',scope};
  if(scope==='shared')return {title:'执行共享写命令？',label:'执行 '+commandPath.at(-1),description:'此命令会修改共享资源或全局设置。',scope,shared:true};
  return {title:'执行未分类命令？',label:'执行 '+commandPath.at(-1),description:'无法确定影响范围，请核对 CLI 原生帮助中的参数与影响。',scope:'unknown'};
}
function commandFeedback(message){
  const feedback=$('#command-feedback');
  feedback.textContent=message;
  feedback.hidden=!message;
}
async function commandInventory(){
  const inventory=await api('/api/codex/skills',{},'codex');
  if(!Array.isArray(inventory.items))throw new Error('暂时无法读取技能清单。');
  return inventory.items;
}
function commandSkillAgents(item){
  const names=(item.other_apps||[]).map(id=>state.agents.find(a=>a.id===id)?.name||id);
  return [...(item.enabled_codex?['Codex']:[]),...names].join('、')||'无';
}
async function commandTarget(values){
  const positional=commandInfo.fields.find(f=>f.positional)?.name;
  const rawValue=values[positional]||values['--id']||values['--name']||values['--provider']||'';
  const raw=(Array.isArray(rawValue)?rawValue[0]:rawValue).trim();
  if(!raw)return '';
  const group=commandPath[0];
  try{
    if(group==='provider'){
      const data=await api('/api/state',{},selected);
      const item=(data.providers||[]).find(row=>row.id===raw);
      return item?`${item.name} · ${item.id}`:raw+'（名称读取失败）';
    }
    if(group==='mcp'){
      const data=await api(selected==='codex'?'/api/codex/mcp':'/api/resources/mcp',{},selected);
      const item=(data.items||[]).find(row=>row.id===raw);
      return item?`${item.name} · ${item.id}`:raw+'（名称读取失败）';
    }
    if(group==='prompts'){
      const data=await api('/api/resources/prompts',{},selected);
      const item=(data.items||[]).find(row=>row.id===raw);
      return item?`${item.name} · ${item.id}`:raw+'（名称读取失败）';
    }
  }catch(error){
    return raw+'（名称读取失败）';
  }
  return raw;
}
async function commandStateSummary(){
  const group=commandPath[0],target=selected;
  if(group==='skills'){
    const data=await api(target==='codex'?'/api/codex/skills':'/api/resources/skills',{},target);
    return '当前技能清单共 '+((data.items||[]).length)+' 项';
  }
  if(group==='mcp'){
    const data=await api(target==='codex'?'/api/codex/mcp':'/api/resources/mcp',{},target);
    return '当前 MCP 服务清单共 '+((data.items||[]).length)+' 项';
  }
  if(group==='prompts'){
    const data=await api('/api/resources/prompts',{},target);
    return '当前提示词清单共 '+((data.items||[]).length)+' 项';
  }
  if(group==='provider'){
    const data=await api('/api/state',{},target);
    return '当前服务连接共 '+((data.providers||[]).length)+' 个';
  }
  const data=await api('/api/state',{},target);
  const hints={config:'请核对配置页面',proxy:'请核对本地代理状态',settings:'请核对偏好设置',auth:'请核对账号状态',failover:'请核对故障转移队列',sessions:'请核对会话列表',daemon:'请核对守护进程状态',env:'请核对环境检查结果',deeplink:'请核对资源页面'};
  if(group==='failover')return '当前服务连接共 '+((data.providers||[]).length)+' 个；'+hints.failover;
  return '面板状态已刷新'+(hints[group]?'；'+hints[group]:'');
}
async function readCommandState(form){
  const check=form.commandCheck;
  if(!check||check.reading||!check.current())return;
  check.reading=true;
  const button=$('#command-readback');
  busy(button,true);
  commandFeedback(check.message+' 正在读取当前状态…');
  try{
    if(check.resource){
      const summary=await commandStateSummary();
      if(!check.current())return;
      commandFeedback(check.message+'\n'+summary+'。请核对资源页面后再决定是否重试。');
    }else{
      const inventory=await commandInventory();
      if(!check.current())return;
      const item=inventory.find(row=>row.id===check.id);
      if(!check.id)commandFeedback(check.message+' 当前技能清单共 '+inventory.length+' 项。');
      else if(!item)commandFeedback(check.message+'\n'+check.id+' · 当前清单没有此安装记录。'+(check.removalVerified?'本次卸载已核对共享安装及各 Agent 的技能目录。':'共享安装和 Codex 文件状态待核对。'));
      else{
        const file={present:'存在',absent:'不存在',unverified:'待核对'};
        commandFeedback([check.message,item.id+' · 已安装，Codex '+(item.enabled_codex?'已启用':'已停用'),
          '已启用 Agent：'+commandSkillAgents(item),'共享安装文件：'+(file[item.source_status]||'待核对')+' · Codex 文件：'+(file[item.live_status]||'待核对')].join('\n'));
      }
    }
    check.checked=true;
  }catch(error){
    if(check.current())commandFeedback(check.message+' 当前状态读取失败，请重新读取。');
  }finally{
    check.reading=false;
    busy(button,false);
    if(check.current())form.querySelector('button[type=submit]').disabled=!check.checked;
  }
}
async function submitWorkbenchCommand(form){
  if(form.dataset.commandPath!==undefined&&form.dataset.commandPath!==commandPath.join('/'))return;
  if(form.dataset.commandApp!==undefined&&form.dataset.commandApp!==selected)return;
  if(form.dataset.pending==='true')return;
  if(form.commandCheck?.current()&&(form.commandCheck.reading||!form.commandCheck.checked)){
    await readCommandState(form);
    return;
  }
  const path=[...commandPath],app=selected,sequence=requestId,intent=commandIntent();
  const current=()=>page==='workbench'&&app===selected&&requestId===sequence&&path.join('/')===commandPath.join('/')&&form===$('#command-form');
  const controls=[...form.querySelectorAll('[data-field]')];
  const values={};
  let skill;
  const positional=commandInfo.fields.find(f=>f.positional)?.name;
  const button=form.querySelector('button[type=submit]');
  function invalid(name,message){
    commandFeedback(message);
    const control=controls.find(el=>el.dataset.field===name);
    if(control){
      control.setAttribute('aria-invalid','true');
      control.setAttribute('aria-describedby','command-feedback');
      control.focus();
    }
  }
  form.dataset.pending='true';
  busy(button,true);
  try{
    for(const el of controls){
      el.removeAttribute('aria-invalid');
      el.removeAttribute('aria-describedby');
      const key=el.dataset.field;
      if(el.type==='checkbox'){if(el.checked)values[key]=true}
      else if(el.value.trim())values[key]=el.value;
    }
    commandFeedback('');
    $('#command-readback').hidden=true;
    $('#command-status-page').hidden=true;
    form.commandCheck=null;
    let description=selectedName()+' · cc-switch '+path.join(' ')+'\n'+intent.description;
    if(intent.skill){
      const spec=(values[positional]||'').trim();
      if(!spec){
        if(!intent.skillOptional)return invalid(positional,'请输入已安装技能的 ID 或目录名。');
        description+='\n目标：'+intent.allTarget;
      }else{
        if(spec.startsWith('-'))return invalid(positional,'请输入已安装技能的 ID 或目录名。');
        if(!intent.shared&&values['--apps']&&values['--apps'].trim()!=='codex')return invalid('--apps','仅支持为 Codex 停用，请填写 codex 或留空。');
        const inventory=await commandInventory();
        if(!current())return;
        const matches=inventory.filter(row=>row.id===spec||row.directory===spec);
        if(!matches.length)return invalid(positional,'当前清单中找不到此技能，请核对 ID 或目录名。');
        skill=matches[0];
        if(matches.length>1||inventory.some(row=>row!==skill&&row.directory===skill.id)){
          return invalid(positional,'技能目录或 ID 匹配多个安装记录，请核对目标。');
        }
        values[positional]=skill.id;
        description+='\n目标：'+skill.name+' · '+skill.id+'\n已启用 Agent：'+commandSkillAgents(skill);
      }
    }else if(intent.scope!=='read_only'){
      const target=await commandTarget(values);
      if(!current())return;
      description+='\n目标：'+(target||'当前 Agent');
    }
    if(intent.scope!=='read_only')description+='\n影响范围：'+scopeLabels[intent.scope];
    const dangerous=/delete|uninstall|reset|clear|remove|logout|stop|restore/i.test(commandPath.at(-1));
    if(!await ask(intent.title,description,intent.label,intent.shared||dangerous)||!current())return;
    let message,removalVerified=false;
    try{
      const response=await post('/api/commands',{path,values,confirmed:true},app);
      if(!current())return;
      if(!skill){result('执行结果',response.output);return}
      removalVerified=intent.shared===true&&response.stage==='verified';
      message='命令已完成。';
    }catch(error){
      if(!current())return;
      if(error.status!==504){invalid(error.field,error.message);return}
      message='命令超时，结果待核对。';
    }
    if(app==='codex'&&path[0]==='skills'&&(skill||path[1]==='list')){
      form.commandCheck={id:skill?.id,message,current,checked:false,removalVerified};
      $('#command-readback').hidden=false;
      await readCommandState(form);
    }else{
      const targetPage={provider:'providers',mcp:'mcp',prompts:'prompts',skills:'skills'}[path[0]];
      if(targetPage){
        const statusButton=$('#command-status-page');
        statusButton.dataset.page=targetPage;
        statusButton.hidden=false;
      }
      form.commandCheck={id:null,message,current,checked:false,removalVerified:false,resource:path[0]};
      $('#command-readback').hidden=false;
      commandFeedback(message+' 请重新读取状态，核对资源页面后再决定是否重试。');
    }
  }catch(error){if(current())commandFeedback(error.message)}
  finally{
    delete form.dataset.pending;
    busy(button,false);
    if(form.commandCheck?.current()&&!form.commandCheck.checked)button.disabled=true;
  }
}
async function loadCommands(id=requestId){const path=commandPath.join('/');const info=await api('/api/commands'+(path?'?path='+encodeURIComponent(path):''));if(id!==requestId||path!==commandPath.join('/'))return;commandInfo=info;renderCommands()}
function renderCommands(){const info=commandInfo;
  const visibleGroups=commandPath.length?(info.groups||[commandPath[0]]):(info.commands||[]).map(c=>c.name);
  $('#content').innerHTML=`<div class="workbench"><div class="group-tabs">${Object.entries(groups).filter(([key])=>visibleGroups.includes(key)).map(([key,label])=>`<button data-open-group="${key}" class="${commandPath[0]===key?'selected':''}">${label}</button>`).join('')}</div><div class="command-breadcrumb"><button data-depth="0">全部功能</button>${commandPath.map((s,i)=>`<span>›</span><button data-depth="${i+1}">${esc(s)}</button>`).join('')}</div>${info.commands?.length?`<div class="command-grid">${info.commands.map(c=>`<button class="command-card" data-command="${esc(c.name)}"><b>${esc(c.name)} ↗</b><span>${esc(c.description||groups[c.name]||'')}</span></button>`).join('')}</div>`:commandPath.length?renderCommandForm(info):'<p class="notice">当前 CLI 没有可用的工作台命令。</p>'}${info.help?`<details class="help-details"><summary>查看 CLI 原生帮助 · 参数说明与取值范围</summary><pre>${esc(info.help)}</pre></details>`:''}</div><div class="hint">ⓘ 工作台基于已安装 CLI 的 --help 生成，按需展开。需要终端输入的登录或交互命令不会在后台执行。</div>`}
function renderCommandForm(info){if(commandPath.join('/')==='auth/login')return selected==='codex'?`<div class="notice">使用 cc-switch 原生设备授权连接 ChatGPT 账号，授权过程会在本页显示进度。</div>${field('account_id','重新授权账号 ID（可选，留空则添加账号）')}<button id="start-login" class="primary" style="margin-top:18px">连接 ChatGPT 账号 ↗</button>`:'<div class="notice">请先切换到 Codex Agent，再进行 ChatGPT 设备授权。</div>';if(info.interactive)return `<div class="notice">此命令需要交互终端。供应商、MCP 和提示词的新增 / 编辑请使用侧栏可视化页面；OAuth 登录或长期运行命令需在服务器终端操作。</div>`;const intent=commandIntent();
  return `<form id="command-form" data-command-path="${esc(commandPath.join('/'))}" data-command-app="${esc(selected)}" class="command-form"><p class="form-hint">当前 Agent：${esc(state.agents.find(a=>a.id===selected)?.name)} · 参数取值请参阅下方原生帮助</p><p id="command-scope" class="form-hint">${esc(intent.description)}${info.scope_summary?' '+esc(info.scope_summary):''}</p>${info.fields.map((f,i)=>f.value?`<label for="cmd-${i}">${esc(f.name)} ${f.required?'*':''}</label>${/snippet|json|config|content/i.test(f.name)?`<textarea id="cmd-${i}" data-field="${esc(f.name)}" ${f.required?'required':''} rows="5"></textarea>`:`<input id="cmd-${i}" data-field="${esc(f.name)}" placeholder="${esc(f.placeholder||f.description)}" ${f.required?'required':''} ${/key|token|password|secret/i.test(f.name)?'type="password" autocomplete="new-password"':''}>`}<p class="form-hint">${esc(f.description)}</p>`:`<label><input type="checkbox" data-field="${esc(f.name)}"> ${esc(f.name)} <span class="muted">${esc(f.description)}</span></label>`).join('')}<div id="command-feedback" class="notice" role="status" hidden></div><button id="command-status-page" type="button" hidden>打开资源页面核对状态</button><button id="command-readback" type="button" hidden>重新读取状态</button><button class="primary" type="submit">${esc(intent.label)} ↗</button></form>`}
async function beginLogin(){const r=await post('/api/auth/login',{account_id:$('#f-account_id').value.trim()});loginJob=r.job_id;$('#login-output').textContent='正在启动设备授权…';$('#login-status').textContent='等待授权';$('#cancel-login').hidden=false;$('#close-login').hidden=true;$('#login-dialog').showModal();pollLogin()}
async function pollLogin(){if(!loginJob)return;try{const r=await api('/api/jobs/'+loginJob);$('#login-output').textContent=r.output||'等待 cc-switch 返回设备授权信息…';if(r.status!=='running'){$('#login-status').textContent={done:'账号已连接',failed:'登录未完成',cancelled:'已取消'}[r.status]||r.status;$('#cancel-login').hidden=true;$('#close-login').hidden=false;return}loginTimer=setTimeout(pollLogin,1500)}catch(e){$('#login-output').textContent=e.message;$('#cancel-login').hidden=true;$('#close-login').hidden=false}}

function renderConnectionNav(){
  $('#connection-list').innerHTML=state.providers.length?state.providers.map(p=>`<button type="button" class="connection-nav-item ${p.id===modelProvider?'selected':''}" data-select-connection="${esc(p.id)}" title="${esc(p.name)}"><span class="connection-monogram">${esc(p.name.slice(0,1).toUpperCase())}</span><span class="connection-nav-name">${esc(p.name)}</span>${p.is_current?'<span class="status-dot" title="数据库当前选择"></span>':''}</button>`).join(''):'<span class="nav-loading">还没有服务连接</span>';
}

function modelCatalog(){
  const records=new Map();
  for(const p of state.providers){if(!p.model)continue;if(!records.has(p.model))records.set(p.model,{name:p.model,providers:[],configured:true,remote:false});records.get(p.model).providers.push(p)}
  for(const name of remoteModels){if(!records.has(name))records.set(name,{name,providers:[],configured:false,remote:true});const r=records.get(name);r.remote=true;if(!r.providers.some(p=>p.id===modelProvider)){const p=state.providers.find(p=>p.id===modelProvider);if(p)r.providers.push(p)}}
  return [...records.values()].sort((a,b)=>(a.name===state.live?.model?-1:b.name===state.live?.model?1:a.name.localeCompare(b.name)));
}

function renderCatalog(){
  const all=modelCatalog();const shown=all.filter(r=>(libraryFilter!=='configured'||r.configured)&&(libraryFilter!=='remote'||r.remote)&&[r.name,...r.providers.map(p=>p.name)].join(' ').toLowerCase().includes(libraryQuery.toLowerCase()));
  $('#catalog-count').textContent=all.length;
  $('#catalog-filters').innerHTML=[['all','全部模型',all.length],['configured','已配置',all.filter(r=>r.configured).length],['remote','远端发现',all.filter(r=>r.remote).length]].map(([value,label,count])=>`<button type="button" data-model-filter="${value}" role="tab" aria-selected="${libraryFilter===value}" class="${libraryFilter===value?'selected':''}">${label}<span>${count}</span></button>`).join('');
  $('#model-catalog').innerHTML=shown.length?shown.map(r=>{const current=Boolean(state.live?.available&&r.name===state.live.model),p=r.providers.find(p=>p.id===modelProvider)||r.providers[0];return `<button type="button" class="model-card ${current?'is-active':''}" data-model-open="${esc(r.name)}" data-model-provider="${esc(p?.id||modelProvider)}" data-search="${esc([r.name,...r.providers.map(p=>p.name)].join(' ').toLowerCase())}"><span class="model-card-top"><span class="model-symbol">${icon('spark')}</span><span class="model-label ${current?'current':''}">${current?'<span class="status-dot"></span>当前文件模型':r.configured?'已配置':'远端发现'}</span></span><strong class="model-card-title" title="${esc(r.name)}">${esc(r.name)}</strong><span class="model-card-subtitle">${esc(r.providers.map(p=>p.name).join(' / ')||'当前服务连接')}</span><span class="model-card-divider"></span><span class="model-card-footer"><span>${icon('layers')}${r.providers.length} 个关联连接</span><span class="model-card-open">配置 ${icon('arrow')}</span></span></button>`}).join(''):`<div class="catalog-empty">${icon(libraryQuery?'search':'layers')}<h3>${libraryQuery?'没有找到匹配的模型':libraryFilter==='remote'?'发现更多可用模型':'这里还没有模型'}</h3><p>${libraryQuery?'试试模型名称或连接名称。':'从当前连接同步模型列表，或手动配置模型名称。'}</p><button type="button" class="secondary" ${libraryQuery?'data-clear-model-search':'data-sync-models'}>${libraryQuery?'清除搜索':'同步模型列表'}</button></div>`;
  $('#catalog-summary').textContent=`${all.filter(r=>r.configured).length} 个已配置模型 · ${state.providers.length} 个服务连接`;
}

function renderModelDrawer(){
  const f=codexDetail.fields,current=codexDetail.is_current;
  $('#model-drawer').innerHTML=`<form id="model-form"><div class="drawer-header"><div class="drawer-kicker">${icon('sliders')}MODEL CONFIGURATION</div><button type="button" class="icon-button" data-close-model aria-label="关闭配置面板">${icon('close')}</button><h2 id="model-drawer-title">配置模型与连接</h2><p>调整 ${esc(codexDetail.name)} 的模型与运行参数。</p><div class="drawer-connection">${icon('layers')}<span>${esc(codexDetail.name)}</span><span class="pill ${current?'success':''}">${current?'当前选择':'独立配置'}</span></div></div><div class="drawer-tabs" role="tablist" aria-label="模型配置分组"><button type="button" id="tab-model" data-drawer-tab="model" role="tab" aria-controls="panel-model" aria-selected="true" tabindex="0" class="selected">模型参数</button><button type="button" id="tab-connection" data-drawer-tab="connection" role="tab" aria-controls="panel-connection" aria-selected="false" tabindex="-1">连接与认证</button><button type="button" id="tab-preview" data-drawer-tab="preview" role="tab" aria-controls="panel-preview" aria-selected="false" tabindex="-1">变更预览<span id="change-count" hidden>0</span></button></div><div class="drawer-body">${compatibleModelOnly()?'<div class="notice compatibility-note">当前连接使用旧版保存接口，可以修改模型名称。连接名称、地址、网站、备注、推理和认证信息尚不能保存。请更新并重启面板服务，再重新加载页面。</div>':''}<section id="panel-model" data-drawer-panel="model" role="tabpanel" aria-labelledby="tab-model"><div class="editor-section-title"><span class="section-number">01</span><div><h3>选择模型</h3><p>填写服务商支持的完整模型 ID。</p></div></div><label for="model-name">模型名称</label><div class="model-input-wrap">${icon('spark')}<input id="model-name" name="model" list="configured-models" value="${esc(f.model)}" placeholder="输入完整模型 ID" required maxlength="200" autocomplete="off" spellcheck="false"></div><datalist id="configured-models">${[...new Set([...state.providers.map(p=>p.model).filter(Boolean),...remoteModels])].map(m=>`<option value="${esc(m)}">`).join('')}</datalist><div class="model-fetch-row"><span id="model-list-hint">${remoteModels.length?'已恢复 '+remoteModels.length+' 个已保存模型，也可手动输入。':'支持手动输入或远端同步。'}</span><button type="button" id="fetch-models" class="text-button">${icon('refresh')}获取模型</button></div><div id="drawer-fetch-feedback" hidden></div><div id="remote-models" class="model-options" ${remoteModels.length?'':'hidden'}>${remoteModels.map(m=>`<button type="button" data-choose-model="${esc(m)}">${esc(m)}</button>`).join('')}</div><div class="editor-section-title reasoning-title"><span class="section-number">02</span><div><h3>推理策略</h3><p>选择适合当前模型和任务的推理级别。</p></div></div><div class="reasoning-options" role="group" aria-label="快捷选择推理强度">${[['low','轻量','较低推理预算','bolt'],['medium','均衡','中等推理预算','sliders'],['high','深入','较高推理预算','spark'],['xhigh','更深入','更高推理预算','rocket']].map(([v,title,note,name])=>`<button type="button" class="reasoning-card ${f.reasoning_effort===v?'active':''}" data-effort="${v}" aria-pressed="${f.reasoning_effort===v}"><span class="reasoning-card-top">${icon(name)}<span class="choice-indicator">${icon('check')}</span></span><strong>${title}</strong><span>${note}</span><code>${v}</code></button>`).join('')}</div><div class="reasoning-caption"><span>当前级别：<strong id="effort-value">${esc(f.reasoning_effort||'模型默认')}</strong></span><button type="button" class="text-button" data-effort="">跟随模型默认</button></div><details class="advanced-settings"><summary>其他模型参数${icon('chevronDown')}</summary><label for="model-effort">完整推理级别</label><select id="model-effort" name="reasoning_effort">${selectOptions(['none','minimal','low','medium','high','xhigh','max','ultra'],f.reasoning_effort)}</select><label for="model-verbosity">回答详细程度</label><select id="model-verbosity" name="verbosity">${selectOptions(['low','medium','high'],f.verbosity)}</select><p class="field-hint">推理级别与详细程度需由具体模型支持。</p></details></section><section id="panel-connection" data-drawer-panel="connection" role="tabpanel" aria-labelledby="tab-connection" hidden><div class="editor-section-title"><span class="section-number">01</span><div><h3>服务连接</h3><p>修改只作用于当前连接。</p></div></div><label for="connection-name">连接名称</label><input id="connection-name" name="name" value="${esc(codexDetail.name)}" required maxlength="150" ${connectionMetadataSupported()?'':'disabled'}><label for="model-endpoint">API 地址</label><div class="model-input-wrap">${icon('globe')}<input id="model-endpoint" name="base_url" type="url" value="${esc(f.base_url)}" placeholder="留空使用官方默认地址" spellcheck="false"></div><label for="model-wire">API 协议</label><select id="model-wire" name="wire_api">${selectOptions(['responses','chat','anthropic'],f.wire_api,'沿用默认协议')}</select><label for="connection-website">网站</label><input id="connection-website" name="website_url" type="url" value="${esc(codexDetail.website_url||'')}" maxlength="2048" ${connectionMetadataSupported()?'':'disabled'}><label for="connection-notes">备注</label><textarea id="connection-notes" name="notes" rows="3" maxlength="20000" ${connectionMetadataSupported()?'':'disabled'}>${esc(codexDetail.notes||'')}</textarea>${!connectionMetadataSupported()&&!compatibleModelOnly()?'<p class="field-hint">当前服务尚未加载连接信息编辑功能；请更新并重启面板服务后重新加载。</p>':''}<div class="editor-section-title reasoning-title"><span class="section-number">02</span><div><h3>认证凭据</h3><p>已保存的密钥不会回传到页面。</p></div></div><label for="model-key">API Key ${f.has_key?'<span class="pill success">已保存</span>':''}</label><div class="model-input-wrap password-wrap">${icon('key')}<input id="model-key" name="api_key" type="password" placeholder="留空保留现有凭据" autocomplete="new-password"><button type="button" class="icon-button" id="toggle-key" aria-label="显示本次输入的密钥">${icon('eye')}</button></div><div class="credential-note">${icon('shield')}<p>仅在填写时替换密钥。密钥不会进入配置预览、搜索结果或剪贴板。</p></div></section><section id="panel-preview" data-drawer-panel="preview" role="tabpanel" aria-labelledby="tab-preview" hidden><div class="editor-section-title"><span class="section-number">03</span><div><h3>检查本次变更</h3><p>仅修改表单管理的字段，保留其他原生设置。</p></div></div><div id="changes-summary" class="changes-summary"></div><div class="drawer-code-heading">${icon('file')}config.toml<button type="button" class="icon-button" data-copy-preview aria-label="复制配置预览">${icon('copy')}</button></div><pre id="config-preview" class="code-view"></pre></section>${diagnosticsSupported()?'<button type="button" class="secondary" data-check-config>检查保存配置</button>':''}<div id="drawer-save-feedback" hidden></div><div id="model-error" class="notice error" role="alert" hidden></div></div><div class="model-savebar"><div id="draft-status" class="save-status">${icon('check')}配置已载入</div><div class="drawer-save-actions"><button type="button" class="secondary" data-close-model>取消</button><button type="button" class="secondary" id="reset-model" disabled>重置</button>${!current?'<button type="submit" class="secondary" id="save-draft" value="save" disabled>仅保存</button>':''}<button type="submit" class="primary" id="apply-model" value="apply" disabled>${icon('check')}${current?'保存并应用':'保存并启用'}</button></div></div></form>`;
  renderModelFetchFeedback();
  if(compatibleModelOnly()||!modelEditingSupported())document.querySelectorAll('#model-form [name],#model-form [data-effort],#toggle-key').forEach(el=>el.disabled=el.name!=='model'||!modelEditingSupported());
  if(!connectionAuthSupported())document.querySelectorAll('#model-endpoint,#model-wire,#model-key,#toggle-key').forEach(el=>el.disabled=true);
}

function handleDrawerCancel(event){event.preventDefault();closeModelDrawer()}

async function openModelDrawer(model,provider,tab='model'){
  const targetAgent=selected,intendedProvider=provider||modelProvider;
  let intendedRequest=requestId;
  if(provider&&(provider!==modelProvider||page!=='models')){
    if(!await canLeave())return;
    if(selected!==targetAgent||requestId!==intendedRequest)return;
    dirty=false;modelProvider=provider;page='models';const pending=load();intendedRequest=requestId;await pending;
  }
  if(requestId!==intendedRequest||selected!==targetAgent||modelProvider!==intendedProvider||!codexDetail||codexDetail.id!==modelProvider||selected!=='codex'||page!=='models')return;
  if(model)$('#model-name').value=model;
  switchDrawerTab(tab);syncDraft();$('#model-drawer').showModal();
}

async function closeModelDrawer(){if(savingModel)return;if(!await canLeave())return;$('#model-drawer').close();renderModelDrawer();baseline=fingerprint();dirty=false;syncDraft();renderSaveFeedback()}

function switchDrawerTab(name){document.querySelectorAll('[data-drawer-tab]').forEach(el=>{const active=el.dataset.drawerTab===name;el.classList.toggle('selected',active);el.setAttribute('aria-selected',String(active));el.setAttribute('tabindex',active?'0':'-1')});document.querySelectorAll('[data-drawer-panel]').forEach(el=>el.hidden=el.dataset.drawerPanel!==name)}

let libraryQuery='',libraryFilter='all',searchEntries=[],searchCursor=0,backendReadOnly=false,backendMode='modern';
function modelEditingSupported(){return !['checking','error'].includes(runtimeState.status)&&(runtimeState.status!=='ready'||runtimeCapability('model_save'))&&(!backendReadOnly||['prototype','provider-json'].includes(backendMode))}
function compatibleModelOnly(){return backendMode==='prototype'||backendMode==='provider-json'}
function compatibilityWriteAllowed(path,method,target){
  if(target!=='codex')return false;
  if(backendMode==='prototype')return method==='POST'&&(/^\/api\/model\/[^/]+$/.test(path)||/^\/api\/(models|speedtest)\/[^/]+$/.test(path)||path==='/api/switch');
  if(backendMode==='provider-json')return (method==='PUT'&&/^\/api\/providers\/[^/]+$/.test(path))||(method==='POST'&&/^\/api\/providers\/[^/]+\/(switch|test|models)$/.test(path));
  return false;
}
async function compatibilityModelDetail(provider,live){
  let mode=backendMode;
  if(mode!=='prototype'){
    try{const raw=await api('/api/providers/'+encodeURIComponent(provider.id));if(!raw.config||typeof raw.config!=='object'||Array.isArray(raw.config))throw new Error('连接配置格式不受支持');mode='provider-json'}
    catch(error){if(error.status!==404)throw error;mode='unsupported'}
  }
  return {detail:readOnlyModelDetail(provider,live),mode};
}
function patchCompatibleRootModel(text,model,expected){
  if(typeof text!=='string')throw new Error('当前连接不是可安全修改的 TOML 配置');
  const newline=text.includes('\r\n')?'\r\n':'\n',lines=text.split(/\r?\n/);
  for(let i=0;i<lines.length;i++){
    const line=lines[i],trimmed=line.trim();if(!trimmed||trimmed.startsWith('#'))continue;if(trimmed.startsWith('['))break;
    const match=line.match(/^(\s*(?:model|"model"|'model')\s*=\s*)("(?:[^"\\]|\\.)*"|'[^']*')(\s*(?:#.*)?)$/);
    if(match){let old;try{old=match[2].startsWith('"')?JSON.parse(match[2]):match[2].slice(1,-1)}catch{throw new Error('此模型使用特殊 TOML 字符串，请加载新版后端后编辑')}
      if((old||'')!==(expected||''))throw new Error('模型已被其他操作更改，请重新读取后再保存');
      lines[i]=match[1]+JSON.stringify(model)+match[3];return lines.join(newline);
    }
    // Refuse uncommon root syntax instead of rewriting an unrelated table or
    // a fake header inside a multiline string. Native CLI output is scalar here.
    if(!/^[A-Za-z_][\w.-]*\s*=\s*(?:"(?:[^"\\]|\\.)*"|'[^']*'|true|false|[+-]?\d[\d._+-]*)(?:\s*#.*)?\s*$/.test(line))throw new Error('当前 TOML 使用复杂根配置，请加载新版后端后编辑');
  }
  if(expected)throw new Error('未能定位原模型字段，请重新读取配置或加载新版后端');
  return 'model = '+JSON.stringify(model)+newline+text;
}
async function saveCompatibleModel(values,activate){
  const model=values.model.trim();
  if(!/^[A-Za-z0-9][A-Za-z0-9._:/@+\-]{0,199}$/.test(model))throw new Error('请输入有效的模型 ID，仅支持字母、数字及 . _ : / @ + -');
  const pid=modelProvider,pathId=encodeURIComponent(pid);
  const fresh=await api('/api/state',{},'codex');
  const row=fresh.providers?.find(p=>p.id===pid);
  if(!row)throw new Error('连接已不存在，请重新读取配置');
  if((row.model||'')!==(codexDetail.fields.model||''))throw new Error('模型已被其他操作更改，请重新读取后再保存');
  if(backendMode==='prototype')await post('/api/model/'+pathId,{model},'codex');
  else if(backendMode==='provider-json'){
    const raw=await api('/api/providers/'+pathId,{},'codex');
    const config={...raw.config,config:patchCompatibleRootModel(raw.config?.config||'',model,row.model)};
    await api('/api/providers/'+pathId,{method:'PUT',body:JSON.stringify({name:raw.name,config,notes:raw.notes||'',website_url:raw.website_url||''})},'codex');
  }else throw new Error('当前后端不支持模型保存');
  if(activate&&!row.is_current)await post('/api/providers/'+pathId+'/switch',{},'codex');
  const after=await api('/api/state',{},'codex'),saved=after.providers?.find(p=>p.id===pid);
  if(saved?.model!==model)throw new Error('保存后的模型值未通过回读校验，请重新读取配置确认结果');
  const applied=Boolean(row.is_current)||activate;
  if(applied&&(!saved.is_current||(Object.hasOwn(after,'live')&&after.live?.model!==model)))throw new Error('模型已保存，但服务器配置文件尚未更新，请检查当前连接状态');
  const verified=applied&&after.live?.model===model;
  return {ok:true,applied:applied?(verified?true:null):false,message:verified?'模型已保存，服务器配置文件已更新':applied?'模型已保存；现有接口未提供文件回读':'模型已保存'};
}

let modelFetchFeedback={provider:null,status:'idle'},modelFetchSequence=0,activeModelFetch=null;
let savingModel=false,savingEditor=false;
async function navigate(nextPage,group){if(nextPage===page&&!group&&page!=='workbench')return;if(savingModel){toast('正在保存配置，请稍候');return}if(!await canLeave())return;dirty=false;if($('#editor').open)$('#editor').close();page=nextPage;commandPath=group?[group]:[];setNav(false);await load()}
async function chooseAgent(id){if(id===selected)return;if(savingModel||!await canLeave())return;dirty=false;libraryQuery='';libraryFilter='all';document.querySelector('.agent-switcher')?.removeAttribute('open');selected=id;modelProvider=null;codexDetail=null;commandPath=[];page='models';setNav(false);await load()}
function applyTheme(theme){document.documentElement.setAttribute('data-theme',theme);$('#theme-toggle').innerHTML=icon(theme==='dark'?'sun':'moon');$('#theme-toggle').setAttribute('aria-label',theme==='dark'?'切换浅色主题':'切换深色主题');storageSet('cc-theme',theme)}
function redactModelDiagnostic(value){
  return String(value||'').replace(/\bsk-[A-Za-z0-9_-]{8,}/g,'[密钥已隐藏]').replace(/((?:authorization|api[-_]?key|access[-_]?token|secret|password)\s*[:=]\s*)(?:bearer\s+)?[^\s,"']+/gi,'$1[已隐藏]').replace(/([?&](?:api_key|key|token|access_token)=)[^&\s)]+/gi,'$1[已隐藏]');
}
function classifyModelFetchError(error){
  const detail=redactModelDiagnostic(error?.message||error),match=detail.match(/\bHTTP(?:\s+error)?(?:\s+status)?[ :]+([1-5]\d{2})\b/i);
  const code=match?Number(match[1]):null;
  let title='模型列表暂时无法同步',message='保留已有模型和未保存的修改。可以手动填写服务商确认支持的模型 ID。';
  if(code===530){title='服务商模型列表接口异常 · HTTP 530';message='上游接口返回 530，暂时无法读取模型列表。已有目录和配置已保留；可稍后重试，或手动填写已确认支持的模型 ID。'}
  else if(code>=500){title=`模型列表服务返回异常 · HTTP ${code}`;message='上游服务未能完成请求。已有列表和配置已保留，可稍后重试。'}
  else if(code===401||code===403){title=`模型列表请求未通过认证或访问策略 · HTTP ${code}`;message='请核对服务商的密钥、账号权限和访问限制；此结果不能单独证明账号没有模型。已有配置不会被修改。'}
  else if(code===429){title='模型列表请求受到限制 · HTTP 429';message='可稍后手动重试，并核对服务商的频率限制和配额。已有列表和配置已保留。'}
  else if(code===404){title='没有找到模型列表接口 · HTTP 404';message='请核对 API 基础地址以及该服务是否提供 /models。即使不提供模型目录，也可以手动配置服务商确认支持的模型 ID。'}
  else if(/timed?\s*out|timeout|超时/i.test(detail)){title='读取模型列表超时';message='没有收到完整的模型列表响应。已有目录和修改已保留，可稍后重试或手动配置。'}
  return {code,title,message,detail};
}
function renderModelFetchFeedback(){
  const record=modelFetchFeedback;
  let html='';
  if(record.provider===modelProvider&&record.status==='loading')html=`<div class="model-fetch-message loading-state" role="status">${icon('refresh')}<div><strong>正在同步模型列表</strong><p>已有配置保持不变，你可以继续浏览。</p></div></div>`;
  else if(record.provider===modelProvider&&['error','empty'].includes(record.status)){
    const info=record.info;
    html=`<div class="model-fetch-message ${record.status==='error'?'warning-state':'empty-state'}" role="status">${icon('info')}<div><strong>${esc(info.title)}</strong><p>${esc(info.message)}</p><div class="model-fetch-actions"><button type="button" class="text-button" data-retry-models>${icon('refresh')}重试</button><button type="button" class="text-button" data-manual-model>${icon('sliders')}手动配置</button></div>${info.detail?`<details class="model-fetch-diagnostic"><summary>诊断详情</summary><pre>${esc(info.detail)}</pre></details>`:''}</div></div>`;
  }
  for(const selector of ['#catalog-fetch-feedback','#drawer-fetch-feedback']){const el=$(selector);if(el){el.innerHTML=html;el.hidden=!html}}
  const loading=record.provider===modelProvider&&record.status==='loading';
  document.querySelectorAll('#sync-catalog,#fetch-models,[data-sync-models],[data-retry-models]').forEach(el=>el.disabled=loading);
}
function catalogStorageKey(detail=codexDetail){return 'cc-model-catalog:'+JSON.stringify(['codex',detail.id,detail.fields.base_url||'',detail.fields.wire_api||''])}
function cleanModelList(models){return Array.isArray(models)?[...new Set(models.filter(m=>typeof m==='string'&&m.trim()).map(m=>m.trim()))]:[]}
function restoreModelCatalog(detail){
  // A null server catalog means the address or credentials no longer match.
  if(Object.hasOwn(detail,'catalog'))return cleanModelList(detail.catalog?.models);
  try{return cleanModelList(JSON.parse(storageGet(catalogStorageKey(detail))||'null')?.models)}catch{return []}
}
async function fetchModelList(){
  const target=modelProvider;
  if(!target)return;
  if(activeModelFetch?.provider===target)return;
  const sequence=++modelFetchSequence;activeModelFetch={provider:target,sequence};
  const current=()=>sequence===modelFetchSequence&&target===modelProvider&&selected==='codex'&&page==='models';
  modelFetchFeedback={provider:target,status:'loading'};renderModelFetchFeedback();
  const hint=$('#model-list-hint');if(hint)hint.textContent='正在从当前连接获取模型列表…';
  try{
    const response=await post('/api/codex/providers/'+encodeURIComponent(target)+'/models',{},'codex');
    if(!current())return;
    const fetched=Array.isArray(response.models)?response.models:[...String(response.output||'').matchAll(/^\s*[│┃|]\s*\d+\s*[┆│┃|]\s*([^│┃|]+?)\s*[│┃|]/gm)].map(m=>m[1].trim());
    const models=[...new Set(fetched.filter(m=>typeof m==='string'&&m.trim()).map(m=>m.trim()))];
    if(models.length){
      remoteModels=models;
      const serverSaved=response.saved===true;
      const browserSaved=serverSaved?false:storageSet(catalogStorageKey(),JSON.stringify({models}));
      if(serverSaved)codexDetail.catalog={models,updated_at:response.updated_at};
      modelFetchFeedback={provider:target,status:'success'};
      $('#remote-models').hidden=false;$('#remote-models').innerHTML=models.map(m=>`<button type="button" data-choose-model="${esc(m)}" title="使用 ${esc(m)}">${esc(m)}</button>`).join('');
      $('#configured-models').innerHTML=[...new Set([...models,...state.providers.map(p=>p.model).filter(Boolean)])].map(m=>`<option value="${esc(m)}">`).join('');
      if(hint)hint.textContent=serverSaved?`已同步并保存 ${models.length} 个模型，刷新后自动恢复。`:browserSaved?`已同步 ${models.length} 个模型并保存在当前浏览器，刷新后自动恢复。`:`已获取 ${models.length} 个模型；当前浏览器无法保存列表。`;
      renderCatalog();
    }else{
      modelFetchFeedback={provider:target,status:'empty',info:{title:'没有识别到模型列表',message:'已有目录和配置已保留。可检查原始响应，或手动填写服务商确认支持的模型 ID；这不代表账号没有模型。',detail:redactModelDiagnostic(response.output)}};
      if(hint)hint.textContent='未识别到模型列表；可手动填写模型名称。';
    }
    return {ok:true,models};
  }catch(error){
    if(!current())return;
    const info=classifyModelFetchError(error);
    modelFetchFeedback={provider:target,status:'error',info};
    if(hint)hint.textContent='列表同步未完成；模型名称仍可手动编辑并保存。';
    return {ok:false,error:info.title};
  }finally{
    if(sequence===modelFetchSequence){activeModelFetch=null;renderModelFetchFeedback()}
  }
}
async function saveModel(event){
  event.preventDefault();if(savingModel||!codexDetail||!modelEditingSupported()||saveReceipt?.stale)return;
  const values=codexValues(),activate=event.submitter?.value==='apply';
  const retry=!dirty&&activate&&pendingApplyRevision();
  if(!dirty&&(!activate||(retry?!runtimeCapability('file_readback'):liveMatch())))return;
  const form=event.target,pid=modelProvider,loadId=requestId;
  const current=()=>selected==='codex'&&modelProvider===pid&&requestId===loadId;
  $('#model-error').hidden=true;if(!pendingApplyRevision())saveReceipt=null;renderSaveFeedback();savingModel=true;form.inert=true;form.setAttribute('aria-busy','true');
  try{
    const compatible=compatibleModelOnly();
    let r;
    if(retry){
      r=await api('/api/providers/'+encodeURIComponent(pid)+'/switch?revision='+encodeURIComponent(retry),{method:'POST'},'codex');
      if(r.ok!==true||r.saved!==true||r.stage!=='verified'||r.revision!==retry||r.applied!==true||r.live?.available!==true)
        throw new Error('未收到此版本的文件核对结果，请重新读取配置。');
    }else if(compatible)r=await saveCompatibleModel(values,activate);
    else r=await api('/api/codex/providers/'+encodeURIComponent(pid)+'/model',{method:'PUT',body:JSON.stringify({...values,revision:codexDetail.revision,activate})},'codex');
    if(!current())return;
    const verified=compatible?r.applied===true:r.stage==='verified'&&runtimeCapability('file_readback');
    saveReceipt={provider:pid,saved:true,stage:verified?'verified':'saved'};
    dirty=false;toast(verified?'已保存并核对服务器文件':'配置已保存');$('#model-drawer').close();
    await load({preserveReceipt:true});
  }catch(error){
    if(!current())return;
    if(error.saved===true&&(!retry||error.revision===retry)){
      saveReceipt={provider:pid,saved:true,stage:error.stage||'apply'};
      if(error.stage&&error.revision&&backendMode==='modern'){
        saveReceipt.revision=error.revision;
        if(!retry){
          const {api_key,name,notes,website_url,...fields}=values;
          codexDetail={...codexDetail,revision:error.revision,live:null,
            ...(connectionMetadataSupported()?{name,notes,website_url}:{}),
            fields:{...codexDetail.fields,...fields,has_key:Boolean(api_key.trim()||codexDetail.fields.has_key)}};
          $('#model-key').value='';
          baseline=JSON.stringify({...values,api_key:''});
        }
      }
    }else if(pendingApplyRevision()&&[404,409].includes(error.status))saveReceipt.stale=true;
    $('#model-error').textContent=error.message;$('#model-error').hidden=false;renderSaveFeedback();
  }finally{
    savingModel=false;form.inert=false;form.removeAttribute('aria-busy');if($('#model-form'))syncDraft();renderSaveFeedback();
  }
}

document.addEventListener('click',event=>{const b=event.target.closest('button');if(!b||(b.type==='submit'&&b.form))return;if(savingModel&&!['theme-toggle','menu','nav-scrim'].includes(b.id)){toast('正在保存配置，请稍候');return}if(b.id==='confirm-accept'){settleConfirm(true);return}if(b.id==='confirm-cancel'){settleConfirm(false);return}action(b,async()=>{
  if(b.id==='fetch-draft-models')await fetchDraftModels();
  else if(b.hasAttribute('data-check-config'))await checkConfiguration();
  else if(b.hasAttribute('data-close-diagnostics'))closeDiagnostics();
  else if(b.id==='open-model-settings'||b.hasAttribute('data-open-model'))await openModelDrawer();
  else if(b.hasAttribute('data-edit-connection'))await openModelDrawer(undefined,b.dataset.editConnection,'connection');
  else if(b.hasAttribute('data-close-model'))await closeModelDrawer();
  else if(b.hasAttribute('data-model-open'))await openModelDrawer(b.dataset.modelOpen,b.dataset.modelProvider);
  else if(b.hasAttribute('data-drawer-tab'))switchDrawerTab(b.dataset.drawerTab);
  else if(b.hasAttribute('data-model-filter')){libraryFilter=b.dataset.modelFilter;renderCatalog()}
  else if(b.hasAttribute('data-clear-model-search')){libraryQuery='';$('#model-search').value='';renderCatalog()}
  else if(b.id==='sync-catalog'||b.hasAttribute('data-sync-models')||b.hasAttribute('data-retry-models'))await fetchModelList();
  else if(b.hasAttribute('data-manual-model')){if(!$('#model-drawer').open)await openModelDrawer();switchDrawerTab('model');$('#model-name').focus()}
  else if(b.hasAttribute('data-select-connection')){if(!await canLeave())return;dirty=false;modelProvider=b.dataset.selectConnection;page=selected==='codex'?'models':'providers';await load()}
  else if(b.id==='toggle-key'){const key=$('#model-key');key.type=key.type==='password'?'text':'password';b.setAttribute('aria-label',key.type==='password'?'显示本次输入的密钥':'隐藏本次输入的密钥')}
  else if(b.id==='open-search')openWorkspaceSearch();
  else if(b.hasAttribute('data-search-entry'))await activateSearchEntry(Number(b.dataset.searchEntry));
  else if(b.hasAttribute('data-add-connection'))await providerEditor();
  else if(b.dataset.agent)await chooseAgent(b.dataset.agent);
  else if(b.dataset.page)await navigate(b.dataset.page);
  else if(b.dataset.group||b.dataset.openGroup)await navigate('workbench',b.dataset.group||b.dataset.openGroup);
  else if(b.id==='menu')setNav(!document.body.classList.contains('nav-open'));
  else if(b.id==='nav-scrim')setNav(false);
  else if(b.id==='theme-toggle')applyTheme(document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark');
  else if(b.id==='refresh'||b.hasAttribute('data-reload-runtime')){if(savingModel||!await canLeave())return;dirty=false;await load()}
  else if(b.id==='create'||b.hasAttribute('data-create')){if(dirty){if(!await canLeave())return;dirty=false;await load()}if(page==='providers'||page==='models')await providerEditor();else if(managedResource()&&page==='skills')skillEditor('install');else if(page==='skills')await navigate('workbench','skills');else resourceEditor()}
  else if(b.hasAttribute('data-configure')){if(!await canLeave())return;dirty=false;modelProvider=b.dataset.configure;page='models';await load()}
  else if(b.hasAttribute('data-edit')||b.hasAttribute('data-provider-settings')){if(dirty){if(!await canLeave())return;dirty=false;await load()}await providerEditor(b.dataset.edit||b.dataset.providerSettings)}
  else if(b.id==='fetch-models')await fetchModelList();
  else if(b.hasAttribute('data-choose-model')){$('#model-name').value=b.dataset.chooseModel;syncDraft()}
  else if(b.hasAttribute('data-effort')){$('#model-effort').value=b.dataset.effort;syncDraft()}
  else if(b.id==='reset-model'){renderModelDrawer();baseline=fingerprint();dirty=false;syncDraft();renderSaveFeedback()}
  else if(b.id==='copy-preview'||b.hasAttribute('data-copy-preview')){if(!navigator.clipboard)throw new Error('浏览器不支持直接复制，请手动选择预览内容');await navigator.clipboard.writeText(previewText(codexValues()));toast('配置预览已复制，未包含密钥')}
  else if(b.id==='view-live'){const live=codexDetail.live;if(!live?.available)throw new Error('当前无法读取服务器配置文件');result('服务器 config.toml · 模型字段',Object.entries(live).filter(([k])=>k!=='available').map(([k,v])=>`${k} = ${JSON.stringify(v)}`).join('\n'))}
  else if(b.dataset.provider){if(b.dataset.provider==='switch'&&!await ask('启用此服务连接？','此操作会更新当前 Agent 的服务器配置。','确认启用'))return;const r=await post('/api/providers/'+encodeURIComponent(b.dataset.id)+'/'+b.dataset.provider);if(b.dataset.provider==='switch'){toast(r.message||'连接切换命令已完成，请核对文件状态');await load()}else result('连接测速结果',r.output)}
  else if(b.dataset.pushModels){b.disabled=true;try{const r=await api('/api/codex/providers/'+encodeURIComponent(b.dataset.pushModels)+'/push-models',{method:'POST'});toast(r.message||'已并入 /model')}catch(e){toast(e.message,true)}b.disabled=false}
else if(b.dataset.delete){if(!await ask('删除此服务连接？','此操作会删除保存的供应商配置。当前生效连接通常需要先切换后才能删除。','删除连接',true))return;const r=await api('/api/providers/'+encodeURIComponent(b.dataset.delete),{method:'DELETE'});toast(r.message||'连接已删除');await load()}
  else if(b.hasAttribute('data-resource-edit'))resourceEditor(b.dataset.resourceEdit);
  else if(b.hasAttribute('data-mcp-sync'))await retryMcp(b.dataset.mcpSync);
  else if(b.hasAttribute('data-market-install'))await installMarketSkill(b.dataset.marketSource,b.dataset.marketInstall);
  else if(b.dataset.skillAction){
    const action=b.dataset.skillAction;
    if(action==='discover'||action==='install')skillEditor(action);
    else await runSkill(action,b.dataset.id?{spec:b.dataset.id}:{});
  }
  else if(b.dataset.resourceAction){const act=b.dataset.resourceAction;if(act!=='info'&&!await ask('应用资源设置？',`对 ${selectedName()} 执行 ${act}，将更新服务器配置。`,'确认执行',act==='delete'))return;const path=[page,act];const info=await api('/api/commands?path='+encodeURIComponent(path.join('/')));const positional=info.fields.find(f=>f.positional);const r=await post('/api/commands',{path,values:positional?{[positional.name]:b.dataset.id}:{},confirmed:true});if(act==='info')result('技能详情',r.output);else{toast('操作完成');await load()}}
  else if(b.id==='command-readback')await readCommandState(b.form);
  else if(b.dataset.command){commandPath.push(b.dataset.command);await loadCommands();updateHeading()}
  else if(b.hasAttribute('data-depth')){commandPath=commandPath.slice(0,Number(b.dataset.depth));await loadCommands();updateHeading()}
  else if(b.hasAttribute('data-close'))await closeResourceEditor()
  else if(b.hasAttribute('data-close-result'))$('#result').close();
  else if(b.id==='start-login'){if(!await ask('连接 ChatGPT 账号？','将使用设备授权，在此服务器上连接 Codex 账号。','开始授权'))return;await beginLogin()}
  else if(b.id==='cancel-login'){await post('/api/jobs/'+loginJob+'/cancel');clearTimeout(loginTimer);$('#login-dialog').close();loginJob=null}
  else if(b.id==='close-login'){$('#login-dialog').close();loginJob=null;await load()}
})});
document.addEventListener('input',event=>{
  if(event.target.id==='skill-market-query'){editMarketQuery(event.target.value);return}
  if(editor?.kind.startsWith('codex-')&&event.target.closest?.('#editor-form'))resourceDraft=true;if(event.target.closest?.('#editor-form')&&editor?.quickAdd&&['f-base_url','f-api_key','f-model'].includes(event.target.id))draftChanged();if(event.target.id==='model-search'){libraryQuery=event.target.value;renderCatalog()}if(event.target.id==='command-search-input'){searchCursor=0;renderWorkspaceSearch()}if(event.target.id==='search'){const value=event.target.value.toLowerCase();document.querySelectorAll('[data-search]').forEach(el=>el.hidden=!el.dataset.search.includes(value))}if(event.target.closest?.('#model-form'))syncDraft()});
document.addEventListener('change',async event=>{if(event.target.closest?.('#editor-form')&&editor?.quickAdd&&event.target.id==='f-wire_api')draftChanged();if(event.target.id==='model-provider'){const next=event.target.value;event.target.value=modelProvider;if(savingModel||!await canLeave())return;dirty=false;modelProvider=next;await load()}else if(event.target.closest?.('#model-form'))syncDraft()});
document.addEventListener('submit',async event=>{
  if(event.target.id==='skill-market-form'){event.preventDefault();await searchSkillMarket();return}
  if(event.target.id==='model-form'){await saveModel(event);return}
  if(event.target.id!=='command-form')return;
  event.preventDefault();
  await submitWorkbenchCommand(event.target);
});
$('#editor-form').addEventListener('submit',async event=>{event.preventDefault();if(savingEditor)return;savingEditor=true;const button=$('#save'),formElement=event.target,fields=$('#editor-fields'),closeButtons=document.querySelectorAll('#editor [data-close]');busy(button,true);fields.inert=true;closeButtons.forEach(control=>control.disabled=true);formElement.setAttribute('aria-busy','true');$('#editor-error').hidden=true;try{if(editor.app!==selected)throw new Error('Agent 已变化，请重新打开编辑器');const form=new FormData(event.target);const data=Object.fromEntries(form);if(editor.kind==='codex-mcp'){await saveCodexMcp(data);return}if(editor.kind==='codex-skill'){await runSkill(editor.action,data,true);return}if(editor.kind==='provider'&&editor.quickAdd&&!(data.config||'').trim()){const values=draftValues();if(!editorReceipt)await validateDraft(values);const response=await api('/api/codex/connections',{method:'POST',body:JSON.stringify({...values,models:editorModels,receipt:editorReceipt})});editorReceipt=null;$('#editor').close();dirty=false;toast(response.message||'已添加，模型请求检测通过');await load();return}if(editor.kind==='provider'){data.config=data.config.trim()?JSON.parse(data.config):null;if(data.config!==null&&(typeof data.config!=='object'||Array.isArray(data.config)))throw new Error('配置必须是 JSON 对象');await api('/api/providers'+(editor.id?'/'+encodeURIComponent(editor.id):''),{method:editor.id?'PUT':'POST',body:JSON.stringify(data)})}else{data.apps=form.getAll('apps');data.config=editor.kind==='mcp'?JSON.parse(data.config):{};await api('/api/resources/'+editor.kind,{method:'PUT',body:JSON.stringify(data)})}draftChanged();$('#editor').close();dirty=false;toast('连接或资源配置已保存');await load()}catch(e){$('#editor-error').textContent=e.message;$('#editor-error').hidden=false;$('#editor-error').focus()}finally{savingEditor=false;fields.inert=false;closeButtons.forEach(control=>control.disabled=false);formElement.removeAttribute('aria-busy');busy(button,false)}});
$('#editor').addEventListener('close',()=>{resourceDraft=false;if(editor?.kind.startsWith('codex-'))$('#editor-fields').innerHTML='';editorReceipt=null;editorValidationSeq++});
$('#editor').addEventListener('cancel',event=>{if(savingEditor||resourceDraft){event.preventDefault();if(!savingEditor)closeResourceEditor()}});
$('#confirm-dialog').addEventListener('cancel',event=>{event.preventDefault();settleConfirm(false)});
$('#login-dialog').addEventListener('cancel',event=>{if(loginJob&&!$('#cancel-login').hidden)event.preventDefault()});
for(const dialog of document.querySelectorAll('dialog'))dialog.addEventListener('click',event=>{if(event.target!==dialog||['confirm-dialog','model-drawer','diagnostics-dialog'].includes(dialog.id)||dialog.id==='editor'&&savingEditor)return;if(dialog.id==='login-dialog'&&loginJob&&!$('#cancel-login').hidden)return;const rect=dialog.getBoundingClientRect();if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom){if(dialog.id==='editor')closeResourceEditor();else dialog.close()}});
$('#diagnostics-dialog').addEventListener('cancel',event=>{event.preventDefault();closeDiagnostics()});
$('#model-drawer').addEventListener('cancel',handleDrawerCancel);
$('#model-drawer').addEventListener('click',event=>{const drawer=$('#model-drawer');if(event.target!==drawer)return;const box=drawer.getBoundingClientRect();if(event.clientX<box.left||event.clientX>box.right||event.clientY<box.top||event.clientY>box.bottom)closeModelDrawer()});
document.addEventListener('invalid',event=>{const panel=event.target.closest?.('[data-drawer-panel]');if(panel){switchDrawerTab(panel.dataset.drawerPanel);setTimeout(()=>event.target.focus(),0)}},true);
document.addEventListener('keydown',event=>{if(!$('#model-drawer').open)return;const current=event.target.closest?.('[data-drawer-tab]');if(!current)return;const tabs=Array.from(document.querySelectorAll('[data-drawer-tab]'));const index=tabs.indexOf(current);if(index<0)return;let next=index;if(event.key==='ArrowRight')next=(index+1)%tabs.length;else if(event.key==='ArrowLeft')next=(index+tabs.length-1)%tabs.length;else if(event.key==='Home')next=0;else if(event.key==='End')next=tabs.length-1;else return;event.preventDefault();switchDrawerTab(tabs[next].dataset.drawerTab);tabs[next].focus()});
window.addEventListener('beforeunload',event=>{if(dirty||resourceDraft){event.preventDefault();event.returnValue=''}});

function openWorkspaceSearch(){if($('#model-drawer').open||$('#editor').open)return;$('#command-search-input').value='';searchCursor=0;$('#search-dialog').showModal();renderWorkspaceSearch();$('#command-search-input').focus()}
function renderWorkspaceSearch(){
  const query=$('#command-search-input').value.trim().toLowerCase();
  const entries=[];
  if(state){for(const p of state.providers)entries.push({title:p.name,subtitle:'服务连接 · '+(p.base_url||'原生认证'),type:'connection',provider:p.id});if(selected==='codex')for(const model of modelCatalog())entries.push({title:model.name,subtitle:'模型 · '+model.providers.map(p=>p.name).join(' / '),type:'model',model:model.name,provider:model.providers[0]?.id})}
  entries.push({title:'模型工作台',subtitle:'页面',type:'page',page:'models'},{title:'服务连接',subtitle:'页面',type:'page',page:'providers'},{title:'高级工作台',subtitle:'页面',type:'page',page:'workbench'});
  searchEntries=entries.filter(e=>(e.title+' '+e.subtitle).toLowerCase().includes(query)).slice(0,10);searchCursor=Math.max(0,Math.min(searchCursor,searchEntries.length-1));
  $('#command-search-results').innerHTML=searchEntries.length?searchEntries.map((e,i)=>`<button type="button" data-search-entry="${i}" class="${i===searchCursor?'selected':''}"><span class="search-result-icon">${icon(e.type==='model'?'spark':e.type==='connection'?'layers':'grid')}</span><span><strong>${esc(e.title)}</strong><small>${esc(e.subtitle)}</small></span>${icon('arrow')}</button>`).join(''):'<div class="search-empty">没有找到匹配的模型或连接</div>';
}
async function activateSearchEntry(index){const entry=searchEntries[index];if(!entry)return;$('#search-dialog').close();if(entry.type==='page'){await navigate(entry.page);return}if(!await canLeave())return;dirty=false;modelProvider=entry.provider;page=selected==='codex'?'models':'providers';await load();if(entry.type==='model')await openModelDrawer(entry.model,entry.provider)}
document.addEventListener('keydown',event=>{if(event.isComposing)return;if((event.metaKey||event.ctrlKey)&&event.key.toLowerCase()==='k'){event.preventDefault();if($('#search-dialog').open)$('#search-dialog').close();else openWorkspaceSearch();return}if(!$('#search-dialog').open)return;if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();searchCursor+=event.key==='ArrowDown'?1:-1;renderWorkspaceSearch()}else if(event.key==='Enter'){event.preventDefault();activateSearchEntry(searchCursor)}});

applyTheme(storageGet('cc-theme')==='dark'?'dark':'light');
hydrateIcons();
load();
