/** 原 V1.3.5 庫存畫面及操作邏輯；資料全部由 FastAPI 取得。 */
import type {RecognitionDraft} from './recognition';
import {api as request} from './api';
import {el,escape as E,errorBlock,errorText,value,type ViewContext} from './common';
export type Storage='refrigerated'|'frozen'|'room_temperature';
export type Status='expired'|'expiring'|'fresh'|'unknown'|'depleted';
export interface Category {id:number;name:string;active:boolean}
export interface Catalog {id:number;name:string;category_ids?:number[];default_unit?:string}
export interface Ingredient {
  id:number;name:string;storage:Storage|null;category_ids?:number[];catalog_id?:number|null;
  purchase_date?:string|null;expiry_date?:string|null;opened_date?:string|null;
  expiry_source?:string;notes?:string;stock_status:'remaining'|'depleted';status:Status;updated_at?:string;
}
export interface Estimate {estimated_date:string|null;basis?:string;warning:string;source_url?:string;rule_version?:string;reference_date?:string;days?:number}
export const stores:Record<string,string>={refrigerated:'冷藏',frozen:'冷凍',room_temperature:'常溫',unknown:'保存方式未知'};
export const statuses:Record<Status,string>={expired:'已過期',expiring:'即將到期',fresh:'未到提醒日',unknown:'效期未知',depleted:'已用完'};
const sources:Record<string,string>={label:'產品標示',estimated:'估算提醒日',unknown:'未知'};
export function expiryCaption(x:Pick<Ingredient,'expiry_date'|'expiry_source'>):string {
  return x.expiry_date?(x.expiry_source==='estimated'?'估算提醒日：':x.expiry_source==='label'?'標示效期：':'登記日期（來源未知）：')+x.expiry_date:'效期未知';
}
export const canApplyEstimate=(date:string,source:string)=>!date||source==='estimated';
export const matchesExpirySource=(x:Pick<Ingredient,'expiry_source'>,source:string)=>!source||(x.expiry_source??'unknown')===source;
const sorts={status:'效期狀態',category:'分類',purchase_date:'購買日期',expiry_date:'有效日期',opened_date:'開封日期',name:'名稱'};
const api=<T>(path:string,options?:Parameters<typeof request>[2])=>request<T>('member',path,options);
const options=(values:Record<string,string>,selected:unknown)=>Object.entries(values).map(([v,label])=>'<option value="'+E(v)+'"'+(String(v)===String(selected)?' selected':'')+'>'+E(label)+'</option>').join('');
const select=(label:string,name:string,values:Record<string,string>,selected:unknown)=>'<label>'+label+'<select name="'+name+'">'+options(values,selected)+'</select></label>';
const input=(label:string,name:string,type:string,v:unknown='',extra='')=>'<label>'+label+'<input name="'+name+'" type="'+type+'" value="'+E(v)+'" '+extra+'></label>';
const link=(page:string|number,label:string,cls='text-link')=>'<a class="'+cls+'" href="#'+E(page)+'">'+label+'</a>';
const button=(label:string,id:string,cls='')=>'<button type="button" id="'+id+'" class="'+cls+'">'+label+'</button>';
const statusTag=(x:Ingredient)=>'<span class="tag '+(['expired','expiring'].includes(x.status)?'warn':'')+'">'+E(statuses[x.status]||x.status)+'</span>';
interface Filters {days:string;sort_by:string;order:string;include_depleted:boolean;keyword:string;category_id:string;storage:string;status:string;expiry_source:string}
const defaults=():Filters=>({days:'3',sort_by:'status',order:'asc',include_depleted:false,keyword:'',category_id:'',storage:'',status:'',expiry_source:''});
export function listQuery(f:Filters):string {
  const q=new URLSearchParams({days:f.days,sort_by:f.sort_by,order:f.order,include_depleted:String(f.include_depleted||f.status==='depleted')});
  for(const k of ['keyword','category_id','storage','status'] as const) if(f[k])q.set(k,f[k]);
  return '/ingredients?'+q.toString();
}
export function formPayload(form:FormData,original:Ingredient|null,catalogId:number|null):Record<string,unknown> {
  const data:Record<string,unknown>={name:value(form,'name').trim(),storage:value(form,'storage'),
    category_ids:form.getAll('category_ids').map(Number).sort((a,b)=>a-b),catalog_id:catalogId,
    purchase_date:value(form,'purchase_date')||null,expiry_date:value(form,'expiry_date')||null,opened_date:value(form,'opened_date')||null,
    expiry_source:value(form,'expiry_source'),notes:value(form,'notes')};
  if(!data.name)throw Error('請輸入食材名稱');
  if(!original){if(!data.storage||data.storage==='unknown')throw Error('請選擇保存方式');return data;}
  if(data.storage==='unknown'&&original.storage==null)delete data.storage;
  const old:Record<string,unknown>={...original,category_ids:[...(original.category_ids||[])].sort((a,b)=>a-b),notes:original.notes||'',catalog_id:original.catalog_id??null,
    purchase_date:original.purchase_date??null,expiry_date:original.expiry_date??null,opened_date:original.opened_date??null,expiry_source:original.expiry_source??'unknown'};
  return Object.fromEntries(Object.entries(data).filter(([k,v])=>JSON.stringify(v)!==JSON.stringify(old[k])));
}
export function createInventory({root,heading,go,toast,active,bindForm}:ViewContext){
  let filters=defaults(),recognitionDraft:RecognitionDraft|null=null;
  const reset=()=>{filters=defaults();recognitionDraft=null;};
  const fail=(current:number,e:unknown)=>{if(active(current)){root.innerHTML='<div class="card">'+errorBlock+'<p>'+link(4,'返回我的冰箱')+'</p></div>';root.querySelector<HTMLElement>('[data-error]')!.textContent=errorText(e);}};
  const categoriesFor=()=>api<Category[]>('/ingredients/categories');
  const catNames=(ids:number[]|undefined,cats:Category[])=>(ids||[]).map(id=>cats.find(c=>c.id===id)?.name||'分類 #'+id).join('、')||'未分類';
  function actions(current:number,id:string,fn:(alive:()=>boolean)=>Promise<void>){
    const b=el<HTMLButtonElement>(id);
    b.onclick=async()=>{
      if(b.disabled)return;b.disabled=true;const err=root.querySelector<HTMLElement>('[data-error]');if(err)err.textContent='';
      try{await fn(()=>active(current));}catch(e){if(active(current)&&err)err.textContent=errorText(e);}
      finally{b.disabled=false;}
    };
  }
  async function list(current:number,mode?:string){
    root.innerHTML=heading(4,'管理你自己的食材庫存')+'<p>讀取中…</p>';
    try{
      const expiring=mode==='expiring';
      const [cats,allItems]=await Promise.all([categoriesFor(),api<Ingredient[]>(expiring?'/ingredients/expiring?days='+filters.days:listQuery(filters))]);
      if(!active(current))return;
      const items=allItems.filter(x=>expiring||matchesExpirySource(x,filters.expiry_source));
      const categories=Object.fromEntries(cats.map(c=>[c.id,c.name]));
      const daysSelect=select('效期範圍','days',{'1':'1 天內','3':'3 天內','5':'5 天內'},filters.days);
      const filterForm='<form id="inventory-filter" class="card"><div class="filter-grid">'+daysSelect+(expiring?'':input('搜尋食材','keyword','search',filters.keyword,'maxlength="80"')+select('分類','category_id',{'':'全部',...categories},filters.category_id)+select('保存方式','storage',{'':'全部',...stores},filters.storage)+select('效期狀態','status',{'':'全部',...statuses},filters.status)+select('效期來源','expiry_source',{'':'全部',...sources},filters.expiry_source)+select('排序','sort_by',sorts,filters.sort_by)+select('順序','order',{asc:'升冪',desc:'降冪'},filters.order))+'</div>'+(expiring?'':'<label class="check-row"><input name="include_depleted" type="checkbox" '+(filters.include_depleted?'checked':'')+'>包含已用完食材</label>')+'<div class="bar"><button type="submit">套用篩選</button>'+button('清除篩選','reset-filter')+'</div></form>';
      root.innerHTML=heading(4,expiring?'即將到期食材（由 API 查詢）':'管理你自己的食材庫存')+'<div class="bar">'+link(5,'＋ 新增食材','action primary-link')+link(4,'全部庫存','action')+link('4/expiring','即將到期','action')+link('5/recognize','AI 圖片辨識','action')+link(18,'效期通知','action')+'</div>'+filterForm+'<div class="section-title"><h2>食材清單</h2><span class="muted">共 '+items.length+' 筆</span></div><div class="grid inventory-grid">'+(items.length?items.map(x=>'<article class="card"><div class="bar">'+statusTag(x)+'<span class="muted">'+E(stores[x.storage??'unknown'])+'</span></div><h3>'+E(x.name)+'</h3><p>'+E(catNames(x.category_ids,cats))+'</p><p>'+E(expiryCaption(x))+'</p>'+link('6/'+x.id,'詳細資料','action')+'</article>').join(''):'<div class="card">沒有符合條件的食材。 '+link(5,'新增食材')+'</div>')+'</div>';
      const form=el<HTMLFormElement>('inventory-filter');
      form.onsubmit=e=>{
        e.preventDefault();const f=new FormData(form);
        filters=expiring?{...filters,days:value(f,'days')}:{days:value(f,'days'),keyword:value(f,'keyword'),category_id:value(f,'category_id'),storage:value(f,'storage'),status:value(f,'status'),expiry_source:value(f,'expiry_source'),sort_by:value(f,'sort_by'),order:value(f,'order'),include_depleted:f.has('include_depleted')};
        if(filters.status==='depleted')filters.include_depleted=true;go(expiring?'4/expiring':4);
      };
      el('reset-filter').onclick=()=>{reset();go(expiring?'4/expiring':4);};
    }catch(e){fail(current,e);}
  }
  async function editor(current:number,id?:string,fromRecognition=false){
    const draft=fromRecognition?recognitionDraft:null;recognitionDraft=null;
    if(fromRecognition&&!draft){go('5/recognize');return;}
    root.innerHTML=heading(5,id?'修改食材':'新增食材')+'<p>讀取中…</p>';
    try{
      const [cats,original]=await Promise.all([categoriesFor(),id?api<Ingredient>('/ingredients/'+id):Promise.resolve(null)]);
      if(!active(current))return;
      const x:Partial<Ingredient>=original||{name:draft?.name||'',storage:draft?null:'refrigerated',category_ids:[],expiry_date:draft?.expiry_date??null,expiry_source:draft?.expiry_date?'label':'unknown',notes:''};
      let catalogId=x.catalog_id??null;
      const missing=(x.category_ids||[]).filter(cid=>!cats.some(c=>c.id===cid)).map(cid=>({id:cid,name:'原分類 #'+cid+'（已停用）',active:false}));
      const categoryChecks=[...cats,...missing].map(c=>'<label class="check-row"><input type="checkbox" name="category_ids" value="'+E(c.id)+'" '+((x.category_ids||[]).includes(c.id)?'checked':'')+'>'+E(c.name)+'</label>').join('');
      root.innerHTML=heading(5,id?'修改食材（未變動欄位不送出）':'新增食材，效期無法確認時可保留未知')+
      '<div class="card"><form id="ingredient-form" class="form inventory-form">'+input('食材名稱','name','text',x.name,'required maxlength="80"')+(id?'':link('5/recognize','圖片辨識候選','action'))+
      '<div class="bar"><button id="catalog-search" type="button">搜尋食材字典</button><button id="catalog-clear" type="button">取消品種連結</button></div><p id="catalog-current" class="muted"></p><div id="catalog-results" aria-live="polite"></div>'+
      '<fieldset><legend>食材分類（可複選）</legend><div class="category-grid">'+(categoryChecks||'目前沒有啟用分類')+'</div></fieldset>'+
      select('保存方式','storage',{...(draft?{unknown:'請選擇保存方式'}:x.storage==null?{unknown:'保存方式未知（舊資料）'}:{}),refrigerated:'冷藏',frozen:'冷凍',room_temperature:'常溫'},x.storage||'unknown')+
      '<div class="filter-grid">'+input('購買日','purchase_date','date',x.purchase_date,'min="1000-01-01" max="9999-12-31"')+input('效期／提醒日','expiry_date','date',x.expiry_date,'min="1000-01-01" max="9999-12-31"')+input('開封日','opened_date','date',x.opened_date,'min="1000-01-01" max="9999-12-31"')+'</div>'+
      select('效期來源','expiry_source',sources,x.expiry_source||'unknown')+'<p class="muted">產品標示優先。估算只供備忘，請確認適用條件；不代表可食用。</p><button type="button" id="estimate">查詢效期估算</button><div id="estimate-result" class="notice" aria-live="polite"></div><button type="button" id="apply-estimate" hidden>確認條件並採用提醒日</button>'+
      '<label>備註<textarea name="notes" rows="3">'+E(x.notes)+'</textarea></label>'+errorBlock+'<div class="bar"><button type="submit" class="primary">儲存食材</button>'+(draft?link('5/recognize','取消／返回辨識結果'):link(id?'6/'+id:4,'取消'))+'</div></form></div>';
      const form=el<HTMLFormElement>('ingredient-form');
      const ctrl=(name:string)=>form.elements.namedItem(name) as HTMLInputElement|HTMLSelectElement;
      const renderCatalog=()=>{el('catalog-current').textContent=catalogId==null?'目前未連結品種，可手動輸入。':'已連結品種 ID：'+catalogId;};renderCatalog();
      function clearDraftLabel(){
        if(draft&&ctrl('expiry_source').value==='label'&&ctrl('expiry_date').value===draft.expiry_date){
          ctrl('expiry_date').value='';ctrl('expiry_source').value='unknown';
        }
      }
      ctrl('name').addEventListener('input',()=>{catalogId=null;renderCatalog();el('catalog-results').replaceChildren();clearDraftLabel();});
      el('catalog-clear').onclick=()=>{catalogId=null;renderCatalog();};
      actions(current,'catalog-search',async alive=>{
        const keyword=ctrl('name').value.trim(),found=await api<Catalog[]>('/ingredients/catalog?'+new URLSearchParams({keyword}));
        if(!alive()||keyword!==ctrl('name').value.trim())return;
        const region=el('catalog-results');region.replaceChildren();
        if(!found.length){region.textContent='字典沒有符合品種，可繼續手動登記。';return;}
        found.forEach(c=>{
          const b=document.createElement('button');b.type='button';b.textContent=c.name;b.onclick=()=>{
            if(ctrl('name').value!==c.name)clearDraftLabel();catalogId=c.id;ctrl('name').value=c.name;
            const ids=new Set((c.category_ids||[]).map(String));
            for(const checkbox of form.querySelectorAll<HTMLInputElement>('[name=category_ids]'))if(ids.has(checkbox.value)&&!missing.some(m=>String(m.id)===checkbox.value))checkbox.checked=true;
            region.replaceChildren();renderCatalog();changedInputs();
          };region.append(b);
        });
      });
      const estimateData=()=>({name:ctrl('name').value.trim(),storage:ctrl('storage').value,purchase_date:ctrl('purchase_date').value,opened_date:ctrl('opened_date').value||null});
      const snapshot=()=>JSON.stringify({...estimateData(),expiry_date:ctrl('expiry_date').value,expiry_source:ctrl('expiry_source').value});
      let pending:{result:Estimate;snapshot:string}|null=null;
      let estimateGeneration=0;
      const region=el('estimate-result'),apply=el<HTMLButtonElement>('apply-estimate');
      const resetEstimate=()=>{estimateGeneration++;pending=null;apply.hidden=true;region.replaceChildren();};
      function changedInputs(){
        resetEstimate();
        // A previously estimated date is no longer based on the current inputs.
        // Do not clear a label or a manually entered unknown-source date.
        if(ctrl('expiry_source').value==='estimated'){
          ctrl('expiry_date').value='';ctrl('expiry_source').value='unknown';
          region.textContent='估算條件已變更，原提醒日已從表單清除；請重新查詢或核對日期（尚未儲存）。';
        }
      }
      for(const name of ['name','storage','purchase_date','opened_date'])ctrl(name).addEventListener('input',changedInputs);
      for(const name of ['expiry_date','expiry_source'])ctrl(name).addEventListener('input',resetEstimate);
      actions(current,'estimate',async alive=>{
        const data=estimateData(),before=snapshot();
        resetEstimate();const generation=estimateGeneration;
        if(!data.name||!data.purchase_date||data.storage==='unknown')throw Error('請先填名稱、保存方式及購買日期');
        const r=await api<Estimate>('/ingredients/estimate-expiry',{method:'POST',data});
        if(!alive()||generation!==estimateGeneration||before!==snapshot())return;
        region.textContent=[r.estimated_date?'備忘提醒日 '+r.estimated_date:'目前無可靠估算日期',r.basis,r.warning].filter(Boolean).join('｜');
        if(r.source_url){
          // Only HTTPS URLs returned by the fixed backend rule list; no HTML injection.
          try{const u=new URL(r.source_url);if(u.protocol==='https:'&&!u.username&&!u.password){
            const a=document.createElement('a');a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';a.textContent=' 查閱參考來源';region.append(a);
          }}catch{/* invalid link is omitted */}
        }
        if(r.estimated_date&&canApplyEstimate(ctrl('expiry_date').value,ctrl('expiry_source').value)){
          pending={result:r,snapshot:before};apply.hidden=false;
        }else if(r.estimated_date){region.append(document.createTextNode('｜已有日期，不會覆蓋。若需改用估算，請先人工清除原日期。'));}
      });
      apply.onclick=()=>{
        if(!pending||pending.snapshot!==snapshot()||!canApplyEstimate(ctrl('expiry_date').value,ctrl('expiry_source').value))return resetEstimate();
        const r=pending.result;
        if(!r.estimated_date||!confirm('確認無更早產品標示，食材與保存條件符合說明？此日期僅為備忘提醒，不代表可食用。'))return;
        ctrl('expiry_date').value=r.estimated_date;ctrl('expiry_source').value='estimated';
        pending=null;apply.hidden=true;region.append(document.createTextNode('｜已填入表單，尚未儲存。'));
      };
      bindForm('ingredient-form',async(f,alive)=>{
        const data=formPayload(f,original,catalogId);
        if(original&&!Object.keys(data).length){if(alive())toast('沒有需要更新的欄位');return;}
        draft?.onSaving();
        try {
          const result=await api<Ingredient>(id?'/ingredients/'+id:'/ingredients',{method:id?'PATCH':'POST',data});
          draft?.onSaved(result.id,result.name);
          if(alive()){toast('食材已儲存');go(draft?'5/recognize':'6/'+result.id);}
        }catch(e){draft?.onFailed();throw e;}
      });
    }catch(e){fail(current,e);}
  }
  async function detail(current:number,id:string){
    root.innerHTML=heading(6,'食材詳細資訊')+'<p>讀取中…</p>';
    try{
      const [cats,x]=await Promise.all([categoriesFor(),api<Ingredient>('/ingredients/'+id)]);
      if(!active(current))return;
      const rows=[['分類',catNames(x.category_ids,cats)],['保存方式',stores[x.storage??'unknown']],['購買日期',x.purchase_date||'未知'],['效期／提醒日',x.expiry_date||'未知'],['開封日期',x.opened_date||'未知'],['效期來源',sources[x.expiry_source??'unknown']],['庫存狀態',x.stock_status==='depleted'?'已用完':'有剩餘'],['備註',x.notes||'無']];
      root.innerHTML=heading(6,x.name)+'<div class="card">'+statusTag(x)+'<dl class="detail-grid">'+rows.map(([k,v])=>'<div><dt>'+E(k)+'</dt><dd>'+E(v)+'</dd></div>').join('')+'</dl>'+errorBlock+'<div class="bar">'+link('5/'+id,'修改食材','action')+(x.stock_status==='remaining'?button('標記有剩餘','remain')+button('標記已用完','consume','danger'):'')+button('刪除食材','delete','danger')+link('15/'+encodeURIComponent(x.name),'查詢營養')+link(4,'返回冰箱')+'</div><p class="muted">已用完不可恢復有剩餘；需要補貨請新增食材。估算提醒日與產品標示不同，效期資訊不代表食用安全。</p></div>';
      for(const [key,v] of [['remain','remaining'],['consume','depleted']])if(document.getElementById(key))actions(current,key,async alive=>{
        if(v==='depleted'&&!confirm('確定標記已用完？此狀態不可恢復。'))return;
        await api('/ingredients/'+id+'/consume',{method:'POST',data:{stock_status:v}});
        if(alive()){toast('使用狀態已更新');go('6/'+id);}
      });
      actions(current,'delete',async alive=>{
        if(!confirm('確定刪除這筆食材？它將不再出現在庫存。'))return;
        await api('/ingredients/'+id,{method:'DELETE'});if(alive()){toast('食材已刪除');go(4);}
      });
    }catch(e){fail(current,e);}
  }
  return {list,editor,detail,reset,prefill:(draft:RecognitionDraft)=>{recognitionDraft=draft;},search:(q:string)=>{filters={...defaults(),keyword:q.trim()};}};
}
