/** Batch22：單張相片多候選，逐項修正確認後才交給原庫存新增表單。 */
import {api} from './api';
import {el,escape as E,errorBlock,errorText,value,type ViewContext} from './common';
export interface Candidate {name:string;confidence:number|null;alternatives:string[];expiry_date:string|null}
interface Recognition {items:Candidate[]}
export interface ReviewRow {candidate:Candidate;name:string;useLabel:boolean;state:'pending'|'skipped'|'saving'|'saved';savedId?:number}
export interface RecognitionDraft {
  name:string;expiry_date:string|null;
  onSaving:()=>void;onFailed:()=>void;onSaved:(id:number,name:string)=>void;
}
export function recognitionForm(f:FormData):{mode:string;data:FormData}{
  const files=[f.get('file'),f.get('camera')].filter((x):x is File=>x instanceof File&&x.size>0);
  const mode=value(f,'mode');
  if(files.length!==1||files[0].size>5*1024*1024)throw Error('請選擇單一 5 MiB 以內的 JPEG/PNG 檔案');
  if(mode!=='food'&&mode!=='receipt')throw Error('辨識模式不合法');
  if(!f.has('consent'))throw Error('請先確認圖片傳送告知');
  const data=new FormData();data.set('file',files[0]);return {mode,data};
}
export const reviewRows=(items:Candidate[]):ReviewRow[]=>items.map(candidate=>({candidate,name:candidate.name,useLabel:false,state:'pending'}));
export function confidenceText(c:number|null|undefined):string{
  return typeof c==='number'&&Number.isFinite(c)&&c>=0&&c<=1?'模型自評 '+Math.round(c*100)+'%（未校準）':'模型未提供信心度';
}
export function reviewValues(row:ReviewRow):{name:string;expiry_date:string|null}{
  const name=row.name.trim();
  if(row.state!=='pending'||!name||Array.from(name).length>80)throw Error('請確認待登記的食材名稱（1～80 字）');
  return {name,expiry_date:row.useLabel?row.candidate.expiry_date:null};
}
export function changeReviewName(row:ReviewRow,name:string):void{
  if(row.state!=='pending')return;
  if(row.name!==name)row.useLabel=false;
  row.name=name;
}
export function createRecognition({root,heading,go,active,bindForm}:ViewContext,choose:(draft:RecognitionDraft)=>void){
  let rows:ReviewRow[]|null=null, previewUrl:string|null=null, rerender:(()=>void)|null=null;
  function clearPreview(){if(previewUrl){URL.revokeObjectURL(previewUrl);previewUrl=null;}}
  const leave=()=>{clearPreview();rerender=null;};
  const reset=()=>{leave();rows=null;};
  function show(n:number){
    leave();
    root.innerHTML=heading(5,'AI 食材／收據圖片辨識')+'<div class="card form"><form id="recognize-form" class="form">'+
      '<label>辨識模式<select name="mode"><option value="food">食材照片</option><option value="receipt">收據照片</option></select></label>'+
      '<label>選擇照片（JPEG／PNG，最多 5 MiB）<input name="file" type="file" accept="image/jpeg,image/png"></label>'+
      '<label>手機拍照<input name="camera" type="file" accept="image/jpeg,image/png" capture="environment"></label>'+
      '<div id="recognition-preview" hidden><img id="recognition-image" alt="待辨識照片預覽" style="max-width:100%;max-height:260px;object-fit:contain"></div>'+
      '<p class="notice">變更照片後須重新辨識，才會替換上次候選。照片將傳給伺服器設定的模型（可能為外部供應商），請先遮蔽個資。辨識結果與標示日期皆須人工核對；信心度若未提供，不會補造分數。</p>'+
      '<label class="check-row"><input type="checkbox" name="consent" required>我確認圖片可交由設定的模型處理</label>'+errorBlock+
      '<div class="bar"><button class="primary" type="submit">辨識候選</button><a class="text-link" href="#5">手動新增食材</a><a class="text-link" href="#4">回冰箱</a></div></form></div><div id="recognized" aria-live="polite"></div>';
    const form=el<HTMLFormElement>('recognize-form');
    const photo=form.elements.namedItem('file') as HTMLInputElement, camera=form.elements.namedItem('camera') as HTMLInputElement;
    for(const [input,other] of [[photo,camera],[camera,photo]] as const){
      input.onchange=()=>{
        clearPreview();other.value='';
        const img=el<HTMLImageElement>('recognition-image'),region=el('recognition-preview');
        img.removeAttribute('src');region.hidden=true;
        const file=input.files?.[0];
        if(file&&file.size<=5*1024*1024&&['image/jpeg','image/png'].includes(file.type)){
          previewUrl=URL.createObjectURL(file);img.src=previewUrl;region.hidden=false;
        }
      };
    }
    function refresh(){if(active(n))results();}
    function results(){
      if(!active(n))return;
      const region=el('recognized');
      if(rows===null){region.replaceChildren();return;}
      const current=rows;
      const pending=current.filter(x=>x.state==='pending').length;
      region.innerHTML='<div class="section-title"><h2>辨識結果與修正</h2><span>待確認 '+pending+'／'+current.length+' 項</span></div>'+
        (current.length?'<div class="grid">'+current.map((r,i)=>{
          const x=r.candidate;
          if(r.state!=='pending')return '<article class="card"><h3>'+E(r.name)+'</h3><p>'+E(r.state==='saved'?'已登記':r.state==='saving'?'儲存中…':'已略過')+'</p>'+
            (r.state==='saved'&&r.savedId?'<a class="action" href="#6/'+r.savedId+'">查看已登記食材</a>':r.state==='skipped'?'<button type="button" id="undo-'+i+'">恢復候選</button>':'')+'</article>';
          return '<article class="card"><h3>'+E(x.name)+'</h3><p>'+E(confidenceText(x.confidence))+'</p>'+
            '<label>確認／修正食材名稱<input id="review-name-'+i+'" maxlength="80" value="'+E(r.name)+'"></label>'+
            '<div class="bar">'+[x.name,...x.alternatives].map((name,j)=>'<button id="candidate-'+i+'-'+j+'" type="button">'+E(name)+'</button>').join('')+'</div>'+
            '<p>候選標示日期：'+E(x.expiry_date||'未辨識')+'</p>'+
            (x.expiry_date?'<label class="check-row"><input type="checkbox" id="review-label-'+i+'" '+(r.useLabel?'checked':'')+'>已核對此食材的實際產品標示，採用上述日期</label>':'')+
            '<p class="error" id="review-error-'+i+'"></p><div class="bar"><button type="button" id="review-next-'+i+'" class="primary">確認並登記</button><button type="button" id="skip-'+i+'">略過</button></div></article>';
        }).join('')+'</div>':'<p class="card">沒有可辨識候選，可重新拍照或手動新增食材。</p>')+
        '<p class="muted">每項須在下一頁選擇保存方式、核對分類及日期並儲存，才會進入冰箱。未儲存的修正只保留於此分頁，重新整理或登出會清除。</p>';
      current.forEach((r,i)=>{
        if(r.state==='skipped'){el('undo-'+i).onclick=()=>{r.state='pending';results();};return;}
        if(r.state!=='pending')return;
        const name=el<HTMLInputElement>('review-name-'+i);
        const label=r.candidate.expiry_date?el<HTMLInputElement>('review-label-'+i):null;
        const update=(s:string)=>{changeReviewName(r,s);name.value=r.name;if(label)label.checked=r.useLabel;};
        name.oninput=()=>update(name.value);
        if(label)label.onchange=()=>{r.useLabel=label.checked;};
        [r.candidate.name,...r.candidate.alternatives].forEach((s,j)=>el('candidate-'+i+'-'+j).onclick=()=>update(s));
        el('skip-'+i).onclick=()=>{r.state='skipped';r.useLabel=false;results();};
        el('review-next-'+i).onclick=()=>{
          try{
            const data=reviewValues(r);
            const updateState=(state:ReviewRow['state'],id?:number)=>{
              if(!rows?.includes(r))return;
              r.state=state;if(id)r.savedId=id;
              rerender?.();
            };
            choose({...data,onSaving:()=>updateState('saving'),onFailed:()=>updateState('pending'),onSaved:(id,name)=>{r.name=name;updateState('saved',id);}});
            go('5/review');
          }catch(e){el('review-error-'+i).textContent=errorText(e);}
        };
      });
    }
    rerender=refresh;results();
    bindForm('recognize-form',async(f,alive)=>{
      const {mode,data}=recognitionForm(f);
      if(rows?.some(r=>r.state==='saving'))throw Error('請等候食材儲存完成');
      if(rows?.some(r=>r.state==='pending')&&!confirm('重新辨識會取代未登記的候選，確定繼續？'))return;
      const controls=[photo,camera,form.elements.namedItem('mode') as HTMLSelectElement];
      controls.forEach(x=>x.disabled=true);
      rows=null;el('recognized').textContent='辨識中，請稍候…';
      try{const r=await api<Recognition>('member','/ingredients/recognize?mode='+mode,{method:'POST',data});if(alive()){rows=reviewRows(r.items);results();}}
      catch(e){if(active(n))el('recognized').textContent=errorText(e);throw e;}
      finally{controls.forEach(x=>x.disabled=false);}
    });
  }
  return {show,reset,leave};
}
