/** UI-008～011、021：料理推薦、詳細、完成確認與日記。 */
import {api,ApiError} from './api';
import {el,escape as E,errorBlock,errorText,value,type ViewContext} from './common';
import {quantity} from './market_rules';
import {expiryCaption,type Ingredient} from './inventory';
import type {FamilyMember,FamilySettings} from './household';
export interface RecipeIngredient {ingredient_id:number|null;name:string;quantity:number;unit:string;available:boolean}
export interface Recipe {cuisine_codes?:string[];method_codes?:string[];id:number;title:string;image_url:string|null;servings:number;minutes?:number;difficulty:'easy'|'medium'|'hard';ingredients:RecipeIngredient[];steps:string[];required_kitchenware?:string[];warnings?:string[]}
interface HistoryRecipe extends Recipe {cooking_id:number;rating:number|null;cooked_at:string}
interface Tool {id:number;name:string;owned:boolean}
interface Consumption {ingredient_id:number;stock_status:'remaining'|'depleted'}
interface Complete {request_id:string;consumptions:Consumption[];rating?:number|null}
interface Completed {cooking_id:number;updated_ingredients:Ingredient[]}
export const cuisines={"taiwanese": "台式", "chinese": "中式", "japanese": "日式", "korean": "韓式", "thai": "泰式", "vietnamese": "越式", "indian": "印度式", "italian": "義式", "french": "法式", "american": "美式", "mediterranean": "地中海式", "fusion": "融合料理"};
export const methods={"steam": "蒸", "boil": "煮", "stir_fry": "炒", "deep_fry": "炸", "pan_fry": "煎", "bake": "烤", "stew": "燉", "braise": "滷", "cold_mix": "涼拌", "air_fry": "氣炸", "sous_vide": "舒肥", "blanch": "汆燙"};
const difficulty={easy:'簡單',medium:'中等',hard:'困難',all:'不限'};
const link=(page:string|number,label:string)=>'<a class="action" href="#'+E(page)+'">'+label+'</a>';
const check=(name:string,id:number,label:string,selected=true)=>'<label class="check-row"><input type="checkbox" name="'+name+'" value="'+id+'" '+(selected?'checked':'')+'>'+E(label)+'</label>';
const warn=(r:Recipe)=>'<div class="notice">'+(r.warnings??[]).map(w=>'<p>'+E(w)+'</p>').join('')+'<p>請人工核對食材、調味料及交叉接觸；AI 不保證食用安全或份量。</p></div>';
export const normalized=(s:string)=>s.normalize('NFKC').trim().toLowerCase();
export function usable(x:Ingredient):boolean{return x.stock_status==='remaining'&&(x.status==='fresh'||x.status==='expiring')&&!!x.expiry_date;}
function positiveIDs(f:FormData,name:string):number[]{return [...new Set(f.getAll(name).map(Number))].filter(x=>Number.isSafeInteger(x)&&x>0);}
function filterCodes(f:FormData,name:string,catalog:Record<string,string>):string[]{
  const codes=[...new Set(f.getAll(name).map(String))];
  if(codes.some(c=>!Object.hasOwn(catalog,c)))throw Error('菜系或烹調方式不合法');
  return codes.sort();
}
function classifications(r:Recipe):string{
  const labels=(codes:string[]|undefined, catalog:Record<string,string>)=>(codes??[]).filter(c=>Object.hasOwn(catalog,c)).map(c=>E(catalog[c])).join('、')||'尚未分類';
  return '<p class="muted">菜系：'+labels(r.cuisine_codes,cuisines)+' · 烹調：'+labels(r.method_codes,methods)+'</p>';
}
function filterGroup(name:string,label:string,catalog:Record<string,string>):string{
  return '<fieldset><legend>'+E(label)+'（可複選，未選＝不限）</legend><div class="recipe-choices">'+Object.entries(catalog).map(([code,title])=>'<label class="check-row"><input type="checkbox" name="'+name+'" value="'+E(code)+'">'+E(title)+'</label>').join('')+'</div></fieldset>';
}
export function recipePayload(f:FormData){
  const servings=Number(value(f,'servings')),count=Number(value(f,'count')),diff=value(f,'difficulty');
  if(!Number.isInteger(servings)||servings<1||servings>12||!Number.isInteger(count)||count<1||count>5||!Object.hasOwn(difficulty,diff))throw Error('人數、筆數或難度不合法');
  if(!f.has('consent'))throw Error('請確認 AI 資料處理告知');
  return {servings,count,difficulty:diff,ingredient_ids:positiveIDs(f,'ingredient_ids'),kitchenware_ids:positiveIDs(f,'kitchenware_ids'),
    member_ids:positiveIDs(f,'member_ids'),cuisine_codes:filterCodes(f,'cuisine_codes',cuisines),method_codes:filterCodes(f,'method_codes',methods),exclude_dislikes:f.has('exclude_dislikes'),allow_missing:f.has('allow_missing'),prioritize_expiring:f.has('prioritize_expiring'),use_preferences:f.has('use_preferences')};
}
/** 1～5 星；未選擇不算 0 星，舊客戶端可省略。 */
export function ratingPayload(f:FormData):{rating:number|null}{
  const raw=value(f,'rating');
  if(raw==='')return {rating:null};
  if(!/^[1-5]$/.test(raw))throw Error('請選擇 1～5 顆星或未評價');
  return {rating:Number(raw)};
}
function ratingPicker(current:number|null=null):string{
  const names=['非常不喜歡','不太喜歡','普通','喜歡','非常喜歡'];
  return '<fieldset class="rating-picker"><legend>料理偏好（選填）</legend><div class="rating-options">'+
    names.map((name,i)=>'<label class="rating-star" title="'+E(name)+'"><input type="radio" name="rating" value="'+(i+1)+'" aria-label="'+(i+1)+' 顆星：'+E(name)+'" '+(current===i+1?'checked':'')+'><span aria-hidden="true">★</span></label>').join('')+
    '<label class="rating-none"><input type="radio" name="rating" value="" '+(current===null?'checked':'')+'>未評價</label></div></fieldset>';
}
function ratingSummary(rating:number|null):string{
  return rating===null?'尚未評價':rating+' / 5 顆星';
}
export function completionPayload(f:FormData,eligible:Ingredient[],request_id:string):Complete{
  const consumptions:Consumption[]=[];
  for(const x of eligible){
    const s=value(f,'status-'+x.id);
    if(s==='remaining'||s==='depleted')consumptions.push({ingredient_id:x.id,stock_status:s});
    else if(s!=='unused')throw Error('確認狀態不合法');
  }
  if(!consumptions.length)throw Error('請至少確認一筆本次實際使用食材；未使用不改庫存。');
  const {rating}=ratingPayload(f);
  return {request_id,consumptions,...(rating===null?{}:{rating})};
}
export function recipeShoppingPayload(r:Recipe,f:FormData){
  const indices=[...new Set(f.getAll('missing').map(String))];
  if(indices.length<1||indices.length>100)throw Error('請選擇 1～100 項缺料');
  return {recipe_id:r.id,items:indices.map(v=>{
    const i=r.ingredients[Number(v)];
    if(!/^\d+$/.test(v)||!i||i.available)throw Error('僅能加入食譜已保存的缺料');
    return {name:i.name,unit:i.unit,quantity:quantity(value(f,'missing-qty-'+v)),checked:false};
  })};
}
export function createRecipes({root,heading,go,toast,active,bindForm}:ViewContext,userId:()=>number|null){
  let results:Recipe[]|null=null;
  let completed:Completed|null=null,completedRecipe='';
  let pendingMemory=new Map<string,Complete>();
  const reset=()=>{results=null;completed=null;completedRecipe='';pendingMemory.clear();};
  const key=(id:string)=>'freshchef-modern.recipe-pending.'+userId()+'.'+id;
  function readPending(id:string):Complete|null{
    const k=key(id);if(pendingMemory.has(k))return pendingMemory.get(k)!;
    try{
      const raw=sessionStorage.getItem(k);
      if(raw){const b=JSON.parse(raw) as Complete;if(b.request_id&&Array.isArray(b.consumptions)&&b.consumptions.length)return b;}
    }catch{}
    return null;
  }
  function savePending(id:string,body:Complete|null){
    const k=key(id);
    if(body)pendingMemory.set(k,body);else pendingMemory.delete(k);
    try{if(body)sessionStorage.setItem(k,JSON.stringify(body));else sessionStorage.removeItem(k);}catch{}
  }
  function failure(page:number,n:number,e:unknown){
    if(!active(n))return;
    root.innerHTML=heading(page,'讀取失敗')+'<div class="card">'+errorBlock+link(8,'回智慧推薦')+link(21,'料理日記')+'</div>';
    root.querySelector<HTMLElement>('[data-error]')!.textContent=errorText(e);
  }
  async function setup(n:number){
    root.innerHTML=heading(8,'選擇食材、廚具與家庭成員')+'<p>讀取中…</p>';
    try{
      const [all,tools,members,settings]=await Promise.all([api<Ingredient[]>('member','/ingredients'),api<Tool[]>('member','/kitchenware?owned=true'),
        api<FamilyMember[]>('member','/family/members'),api<FamilySettings>('member','/family/settings')]);
      if(!active(n))return;
      const foods=all.filter(usable);
      root.innerHTML=heading(8,'依有效庫存、廚具、用餐人數及飲食限制推薦')+
        '<form id="recipe-form" class="card form"><div class="filter-grid"><label>用餐人數<input name="servings" type="number" min="1" max="12" required value="'+E(settings.servings)+'"></label>'+
        '<label>推薦筆數<input name="count" type="number" min="1" max="5" required value="3"></label>'+
        '<label>料理難度<select name="difficulty">'+Object.entries(difficulty).map(([k,l])=>'<option value="'+k+'" '+(k==='all'?'selected':'')+'>'+l+'</option>').join('')+'</select></label></div>'+
        '<div class="grid">'+filterGroup('cuisine_codes','料理風格／菜系',cuisines)+filterGroup('method_codes','烹調方式',methods)+'</div>'+
        '<div class="grid"><fieldset><legend>候選食材（有登記日期且未逾日期）</legend><div class="recipe-choices">'+(foods.map(x=>check('ingredient_ids',x.id,x.name+'（'+expiryCaption(x)+'）')).join('')||'無符合食材')+ '</div><p class="muted">估算提醒日不代表食用安全，請人工確認保存條件與食材狀況。</p>'+link(4,'管理食材')+'</fieldset>' +
        '<fieldset><legend>已擁有的廚具</legend><div class="recipe-choices">'+(tools.map(x=>check('kitchenware_ids',x.id,x.name)).join('')||'無已擁有廚具')+'</div>'+link(7,'管理廚具')+'</fieldset>'+
        '<fieldset><legend>用餐成員（未選時套用全部）</legend><div class="recipe-choices">'+(members.map(x=>check('member_ids',x.id,x.name)).join('')||'尚無家庭成員')+'</div>'+link(19,'家庭限制設定')+'</fieldset></div>'+
        '<label class="check-row"><input type="checkbox" name="exclude_dislikes" checked>排除忌口與不喜歡食材（選定成員的過敏原始終排除）</label>'+
        '<label class="check-row"><input type="checkbox" name="allow_missing" checked>允許推薦缺少的食材</label>'+
        '<label class="check-row"><input type="checkbox" name="prioritize_expiring" checked>優先使用即將到期食材</label>'+
        '<label class="check-row"><input type="checkbox" name="use_preferences" checked>依我的料理偏好推薦</label><p class="muted">依最近最多 100 筆已評價的料理紀錄調整排序；高星優先、低星降低、3 星中性。未評價不計入。即期與限制仍優先；可取消勾選使用原排序。</p>'+
        '<p class="notice">會將必要食材名稱、廚具及飲食限制傳給伺服器設定的 AI（可能是外部供應商），不傳家人姓名、帳密、星級或完整料理日記。偏好可能影響候選清單及回傳排序。請確認同意再送出。過敏字串比對有限，仍須人工核對。</p>'+
        '<label class="check-row"><input type="checkbox" name="consent" required>我確認可傳送上述資料給設定的 AI</label>'+errorBlock+
        '<div class="bar"><button class="primary" type="submit">產生料理推薦</button>'+link(21,'料理日記')+'</div><p id="recipe-progress" class="muted"></p></form>';
      bindForm('recipe-form',async(f,alive)=>{
        const data=recipePayload(f);el('recipe-progress').textContent='模型生成中，請稍候…';
        try{const list=await api<Recipe[]>('member','/recipes/recommendations',{method:'POST',data});if(alive()){results=list;go(9);}}
        finally{if(alive())el('recipe-progress').textContent='';}
      });
    }catch(e){failure(8,n,e);}
  }
  function cards(items:Recipe[]):string{
    return '<div class="grid">'+items.map(r=>'<article class="card"><div class="recipe-art" aria-hidden="true">🍳</div><h3>'+E(r.title)+'</h3><p>'+E(r.servings)+' 人份 · '+E(r.minutes??'—')+' 分鐘 · '+E(difficulty[r.difficulty])+'</p>'+classifications(r)+'<p>'+r.ingredients.filter(i=>i.available).length+' 項有庫存／'+r.ingredients.length+' 項食材（推薦當時）</p>'+link('10/'+r.id,'查看料理')+'</article>').join('')+'</div>';
  }
  function result(){
    root.innerHTML=heading(9,'推薦結果已由後端保存，不會扣庫存')+'<div class="bar">'+link(8,'重新設定推薦')+link(21,'料理日記')+'</div>'+
      (results===null?'<p class="card">目前沒有此次推薦結果。重新整理後仍可從已完成的料理日記查詢食譜。</p>':results.length?cards(results):'<p class="card">沒有符合條件的食譜。可調整菜系、烹調方式、難度或允許缺料；不要放寬過敏限制。</p>');
  }
  async function detail(n:number,id:string){
    root.innerHTML=heading(10,'讀取料理食譜')+'<p>讀取中…</p>';
    try{
      const r=await api<Recipe>('member','/recipes/'+id);if(!active(n))return;
      root.innerHTML=heading(10,r.title)+'<div class="card"><div class="recipe-art" aria-hidden="true">🍲</div><h2>'+E(r.title)+'</h2><p>'+E(r.servings)+' 人份 · '+E(r.minutes??'—')+' 分鐘 · '+E(difficulty[r.difficulty])+'</p>'+classifications(r)+
        '<h3>所需食材（推薦當時）</h3><div class="recipe-ingredients">'+r.ingredients.map(i=>'<div class="listrow"><span>'+E(i.name)+'</span><span>'+E(i.quantity)+' '+E(i.unit)+'</span><span class="tag '+(i.available?'':'warn')+'">'+(i.available?'有庫存':'缺少')+'</span></div>').join('')+'</div>'+
        '<h3>所需廚具</h3><p>'+E((r.required_kitchenware??[]).join('、')||'無指定')+'</p><h3>料理步驟</h3><ol>'+r.steps.map(s=>'<li>'+E(s)+'</li>').join('')+'</ol>'+warn(r)+
        '<div class="bar">'+link('11/'+id,'料理完成確認')+link(9,'回推薦結果')+link(21,'料理日記')+'</div><p class="muted">圖片目前使用原介面圖示，未生成料理照片。</p></div>'+
        (r.ingredients.some(i=>!i.available)?'<form id="recipe-shopping" class="card form"><h2>確認缺料轉採買</h2><p class="muted">依推薦時的缺料紀錄，請核對現有庫存與實際需求。待買同名同單位取較大數量，不累加、不入庫。</p>'+r.ingredients.map((i,k)=>i.available?'':'<div class="filter-grid"><label class="check-row"><input type="checkbox" name="missing" value="'+k+'" checked>'+E(i.name)+'（'+E(i.unit)+'）</label><label>確認需求<input type="number" name="missing-qty-'+k+'" min="0.001" max="999999" step="0.001" required value="'+E(i.quantity)+'"></label></div>').join('')+errorBlock+'<button type="submit" class="primary">加入採買清單</button></form>':'<p class="card">此食譜推薦時沒有缺料。</p>');
      if(r.ingredients.some(i=>!i.available))bindForm('recipe-shopping',async(f,alive)=>{
        await api('member','/shopping/from-recipe',{method:'POST',data:recipeShoppingPayload(r,f)});
        if(alive()){toast('缺料已加入採買清單');go(12);}
      });
    }catch(e){failure(10,n,e);}
  }
  async function finish(n:number,id:string){
    root.innerHTML=heading(11,'逐筆確認本次使用食材')+'<p>讀取中…</p>';
    const who=userId();
    try{
      const r=await api<Recipe>('member','/recipes/'+id);
      if(!active(n))return;
      if(completed&&completedRecipe===id){
        root.innerHTML=heading(11,'料理完成')+'<div class="card"><h2>已保存料理紀錄 #'+E(completed.cooking_id)+'</h2>'+completed.updated_ingredients.map(x=>'<p>'+E(x.name)+'：'+(x.stock_status==='depleted'?'已用完':'有剩餘')+'</p>').join('')+'<p class="muted">可在料理日記查看、修改或取消本次評價，下次啟用偏好推薦時會重新計算。</p>'+link(21,'查看料理日記')+'<button id="another" type="button">開始另一次料理</button></div>';
        el('another').onclick=()=>{completed=null;completedRecipe='';go('11/'+id);};return;
      }
      const pending=readPending(id);
      const submit=async(body:Complete,alive:()=>boolean)=>{
        if(userId()!==who)return;
        savePending(id,body);
        try{
          const out=await api<Completed>('member','/recipes/'+id+'/complete',{method:'POST',data:body});
          if(userId()===who){savePending(id,null);if(alive()){completed=out;completedRecipe=id;toast('料理紀錄已保存');go('11/'+id);}}
        }catch(e){
          if(userId()===who&&alive()){
            if(e instanceof ApiError&&[400,404].includes(e.status)){savePending(id,null);throw e;}
            toast(errorText(e)+'；保留原請求供安全重送。');go('11/'+id);
          }
        }
      };
      if(pending){
        root.innerHTML=heading(11,'先處理尚未確認結果的料理請求')+'<div class="card"><p>上一筆可能已成功，不要重新建立 UUID。請用相同內容重送，後端會回原結果。</p><p class="muted">請求識別碼：'+E(pending.request_id)+'</p><form id="retry-complete">'+errorBlock+'<button class="primary" type="submit">重送原請求</button></form><div class="bar">'+link(21,'先查看料理日記')+'<button id="discard" type="button">放棄本機重送紀錄</button></div><p>若查驗紀錄後確定不再重送，才放棄；這不會復原資料庫已提交的料理。</p></div>';
        bindForm('retry-complete',(_,alive)=>submit(pending,alive));el('discard').onclick=()=>{if(confirm('已查看料理日記並確認不再重送？放棄不會復原資料庫紀錄。')){savePending(id,null);go('11/'+id);}};return;
      }
      const all=await api<Ingredient[]>('member','/ingredients');if(!active(n))return;
      const names=new Set(r.ingredients.map(x=>normalized(x.name)));
      const eligible=all.filter(x=>usable(x)&&names.has(normalized(x.name)));
      root.innerHTML=heading(11,r.title)+'<div class="card"><p>請只選實際使用的食材。未使用不異動；有剩餘或已用完由你確認，已用完不可恢復。</p>'+warn(r)+
        (eligible.length?'<form id="complete-form" class="form">'+eligible.map(x=>'<label>'+E(x.name)+'（'+E(expiryCaption(x))+'，批次 #'+E(x.id)+'）<select name="status-'+x.id+'"><option value="unused">未使用</option><option value="remaining">有剩餘</option><option value="depleted">已用完</option></select></label>').join('')+ratingPicker()+errorBlock+'<button class="primary" type="submit">確認完成料理</button></form>':'<p>沒有可確認的有效庫存食材，請先登記食材。原契約至少需一筆使用確認。</p>')+
        '<div class="bar">'+link('10/'+id,'回料理詳細')+link(4,'回冰箱')+'</div></div>';
      if(eligible.length)bindForm('complete-form',async(f,alive)=>{
        const body=completionPayload(f,eligible,crypto.randomUUID());
        if(!confirm('確定保存本次料理並依選擇更新庫存？'))return;
        await submit(body,alive);
      });
    }catch(e){failure(11,n,e);}
  }
  async function history(n:number){
    root.innerHTML=heading(21,'已完成料理的紀錄')+'<p>讀取中…</p>';
    try{
      const rows=await api<HistoryRecipe[]>('member','/recipes/history');if(!active(n))return;
      root.innerHTML=heading(21,'依完成順序顯示，每次料理一筆')+link(8,'新增料理推薦')+(rows.length?'<div class="recipe-grid">'+rows.map(r=>
        '<article class="card recipe-card"><div class="recipe-art" aria-hidden="true">🍳</div><h3>'+E(r.title)+'</h3><p>'+E(r.servings)+' 人份 · '+E(r.minutes??'—')+' 分鐘 · '+E(difficulty[r.difficulty])+'</p>'+classifications(r)+
        '<p class="muted">紀錄 #'+E(r.cooking_id)+' · '+E(new Date(r.cooked_at).toLocaleString('zh-TW',{timeZone:'Asia/Taipei'}))+'</p>'+
        '<p class="rating-saved" id="rating-saved-'+E(r.cooking_id)+'" role="status">'+E(ratingSummary(r.rating))+'</p>'+
        '<form id="rating-form-'+E(r.cooking_id)+'" class="rating-form">'+ratingPicker(r.rating)+errorBlock+'<button type="submit">儲存評價</button></form>'+link('10/'+r.id,'查看料理')+'</article>').join('')+'</div>':'<div class="card">尚無料理紀錄。</div>');
      for(const r of rows)bindForm('rating-form-'+r.cooking_id,async(f,alive)=>{
        const data=ratingPayload(f);
        const out=await api<{cooking_id:number;rating:number|null}>('member','/recipes/history/'+r.cooking_id+'/rating',{method:'PUT',data});
        if(alive()){el('rating-saved-'+r.cooking_id).textContent=ratingSummary(out.rating);toast(out.rating===null?'已取消評價':'評價已儲存');}
      });
    }
    catch(e){failure(21,n,e);}
  }
  return {setup,result,detail,finish,history,reset};
}
