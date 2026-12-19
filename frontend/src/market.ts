/** UI-013/014：公開 DB 報價讀取。同名相容單位、來源分組、整包進位。 */
import {api} from './api';
import {el,escape as E,errorBlock,errorText,value,type ViewContext} from './common';
import {marketStores,priceQuery,productPage,quantity,scaled,quotesFor,compatibleUnit,quoteUnits,totalText,safeSource,cleanText,basketCompare,basketLowest,combineBasket,basketQuantity,type BasketItem,type PriceOffer} from './market_rules';
const sourceTitle=(s:PriceOffer['source_type'])=>s==='verified'?'有來源觀測報價':'合成展示估價（非真實售價）';
const notice='<p class="notice">合成展示報價不是真實售價。具來源報價也是觀測紀錄，非即時價格、庫存或促銷保證；不同來源不混合排名。</p>';
const available=(o:PriceOffer)=>o.availability==='in_stock'?'觀測為有貨':o.availability==='out_of_stock'?'觀測為缺貨':'供貨未知';
function source(o:PriceOffer){
  if(o.source_type==='demo')return '<p class="muted">合成展示・無實際來源與觀測時間</p>';
  const url=safeSource(o.source_url);
  return '<p class="muted">有來源報價 · '+E(o.observed_at??'觀測時間缺漏')+' '+(url?'<a href="'+E(url)+'" target="_blank" rel="noopener noreferrer">查看來源</a>':'（無有效來源連結）')+'</p>';
}
const offerRow=(o:PriceOffer,extra='')=>'<div class="market-offer listrow"><div class="grow"><h3>'+E(o.store)+' · '+E(o.product_name)+'</h3><p>'+E(o.package_quantity)+' '+E(o.unit)+'／包 · '+E(o.currency)+' '+E(o.price)+'／包 · '+available(o)+'</p>'+source(o)+extra+'</div></div>';
export function createMarket({root,heading,go,active,bindForm}:ViewContext){
  let keyword='',store='',need:{name:string;quantity:number;unit:string}|null=null;
  let selectedBasket:BasketItem[]=[];
  const reset=()=>{keyword='';store='';need=null;selectedBasket=[];};
  const selectBasket=(items:readonly BasketItem[])=>{selectedBasket=items.map(({name,quantity,unit})=>({name,quantity,unit}));};
  const prefill=(name:string,quantity:number,unit:string)=>{need={name,quantity,unit};};
  function failure(page:number,n:number,e:unknown){
    if(!active(n))return;root.innerHTML=heading(page,'報價讀取失敗')+'<div class="card">'+errorBlock+'<a class="action" href="#13">回賣場比價</a><button id="market-retry">重試</button></div>';
    root.querySelector<HTMLElement>('[data-error]')!.textContent=errorText(e);el('market-retry').onclick=()=>go(location.hash.slice(1));
  }
  async function show(n:number){
    root.innerHTML=heading(13,'資料庫報價搜尋')+'<p>讀取中…</p>';
    try{
      const rows=await api<PriceOffer[]>('member',priceQuery(keyword,store),{auth:false});if(!active(n))return;
      const stores=[...new Set(rows.map(o=>o.store))];
      root.innerHTML=heading(13,'查詢各賣場包裝報價')+notice+'<form id="market-search" class="card filter-grid"><label>商品關鍵字<input name="keyword" maxlength="80" value="'+E(keyword)+'"></label><label>賣場<select name="store">'+['',...marketStores].map(s=>'<option value="'+E(s)+'" '+(store===s?'selected':'')+'>'+E(s||'全部賣場')+'</option>').join('')+'</select></label><button type="submit">查詢</button>'+errorBlock+'</form>'+
        '<div class="grid market-grid store-grid">'+(stores.map(storeName=>{
          const group=rows.filter(o=>o.store===storeName);
          return '<article class="card store-card"><h2>'+E(storeName)+'</h2><p class="muted">有來源 '+group.filter(o=>o.source_type==='verified').length+' 筆・展示 '+group.filter(o=>o.source_type==='demo').length+' 筆</p>'+(['verified','demo'] as const).map(s=>{
            const subset=group.filter(o=>o.source_type===s);
            return subset.length?'<section class="store-source"><h3>'+sourceTitle(s)+'</h3>'+subset.map(o=>'<div class="store-product"><h4>'+E(o.product_name)+'</h4><p>'+E(o.package_quantity)+' '+E(o.unit)+'／包 · '+E(o.currency)+' '+E(o.price)+'／包 · '+available(o)+'</p>'+source(o)+'<a class="action" href="#'+E(productPage(o.product_name))+'">商品詳細・整包估價</a></div>').join('')+'</section>':'';
          }).join('')+'</article>';
        }).join('')||'<p class="card">沒有符合條件的商品報價。</p>')+'</div>';
      bindForm('market-search',async(f,alive)=>{const k=value(f,'keyword').trim(),s=value(f,'store');priceQuery(k,s);if(alive()){keyword=k;store=s;need=null;go(13);}});
    }catch(e){failure(13,n,e);}
  }
  async function basket(n:number){
    const links='<div class="bar"><a class="action" href="#12">返回採買清單</a><a class="action" href="#13">手動查詢賣場</a></div>';
    if(!selectedBasket.length){
      root.innerHTML=heading(13,'採買清單比價')+links+'<p class="card">目前沒有比價選取項目，請返回採買清單勾選。</p>';return;
    }
    root.innerHTML=heading(13,'採買清單比價')+links+'<p>讀取各賣場報價中…</p>';
    try{
      const items=selectedBasket,needs=combineBasket(items);
      // API 本來即可讀取完整公開報價，單次 GET 取同一批資料；不傳會員採買名稱或 ID。
      const offers=await api<PriceOffer[]>('member',priceQuery(),{auth:false});if(!active(n))return;
      const cards=basketCompare(items,offers);
      const hasQuotes=cards.some(c=>c.groups.length);
      root.innerHTML=heading(13,'已選採買需求 · 依賣場比較')+notice+links+
        '<section class="card"><div class="bar"><h2>已選 '+items.length+' 項 · '+needs.length+' 種需求</h2><button id="basket-refresh">重新讀取報價</button></div><div class="basket-needs">'+needs.map(x=>'<span class="tag">'+E(x.name)+' '+E(basketQuantity(x.amount))+' '+E(x.unit)+'</span>').join('')+'</div><p class="muted">使用勾選當時的需求快照；同名的克／公斤或毫升／公升會換算並合併後整包進位；其他單位須相同。不推測重量或容量，不含運費與折扣。供貨未知僅供參考。部分估價不參與最低完整估價比較。</p></section>'+
        '<div class="grid market-grid store-grid" id="basket-results">'+cards.map(c=>'<article class="card store-card basket-store" data-store="'+E(c.store)+'"><h2>'+E(c.store)+'</h2>'+
          (hasQuotes?c.groups.map(g=>{
            const lowest=g.complete&&g.total===basketLowest(cards,g.source);
            const summary=g.covered===0?'無可估價報價':(g.complete?'完整估價':'部分估價')+' NT$ '+totalText(g.total);
            return '<section class="store-source basket-source" data-source="'+g.source+'"><h3>'+sourceTitle(g.source)+'</h3><div class="basket-summary"><strong>'+E(summary)+'</strong><span>'+g.covered+'／'+needs.length+' 項可估價</span></div>'+
              (lowest?'<p class="basket-lowest">本來源組最低完整估價'+(g.unknown?'（供貨含未知）':'')+'</p>':'')+
              (g.unknown?'<p class="muted">含供貨未知項目，請實際確認。</p>':'')+
              g.rows.map(r=>'<div class="store-product basket-line"><h4>'+E(r.need.name)+'</h4><p>需求 '+E(basketQuantity(r.need.amount))+' '+E(r.need.unit)+'</p>'+
                (r.quote?'<p>'+E(r.quote.packs.toString())+' 包 × NT$ '+E(totalText(scaled(r.quote.offer.price,2)))+'（每包 '+E(r.quote.offer.package_quantity)+' '+E(r.quote.offer.unit)+'）</p><strong>NT$ '+E(totalText(r.quote.totalCents))+'</strong><p class="muted">'+available(r.quote.offer)+'</p>'+source(r.quote.offer):
                '<p class="muted basket-missing">'+E(r.reason)+' · 不計入金額</p>')+'</div>').join('')+'</section>';
          }).join(''):('<p class="muted">沒有任何選定品名的報價，無法估價。</p>'+needs.map(x=>'<div class="store-product"><h4>'+E(x.name)+'</h4><p>需求 '+E(basketQuantity(x.amount))+' '+E(x.unit)+'</p><p class="muted basket-missing">無同名報價</p></div>').join('')))+'</article>').join('')+'</div>';
      el('basket-refresh').onclick=()=>go('13/selected');
    }catch(e){failure(13,n,e);}
  }
  async function product(n:number,name:string){
    root.innerHTML=heading(14,'讀取商品報價')+'<p>讀取中…</p>';
    try{
      name=cleanText(name,80);
      const all=await api<PriceOffer[]>('member',priceQuery(name),{auth:false});if(!active(n))return;
      const rows=all.filter(o=>o.product_name===name);
      const prev=need?.name===name?need:null;
      const units=quoteUnits(rows.map(o=>o.unit),prev?.unit);
      let chosen=prev?prev.unit:units[0]??'',qty=prev?.quantity??1;
      const renderQuotes=()=>{
        const target=el('quote-results');
        if(!units.includes(chosen)){target.textContent='沒有相容單位的報價，請人工確認需求單位與數量；系統不推測重量或容量。';return;}
        target.innerHTML=(['verified','demo'] as const).map(s=>{
          const ranked=quotesFor(rows.filter(o=>o.currency==='TWD'),name,chosen,qty,s);
          const excluded=rows.filter(o=>o.source_type===s&&compatibleUnit(o.unit,chosen)&&(o.availability==='out_of_stock'||o.currency!=='TWD'));
          return '<section class="card"><h2>'+(s==='verified'?'有來源觀測報價':'合成展示估價（非真實售價）')+'</h2><p class="muted">依整包總額排序；供貨未知亦僅供參考。</p>'+
            (ranked.length||excluded.length?'<div class="grid market-grid store-grid">'+[...new Set([...ranked.map(x=>x.offer.store),...excluded.map(o=>o.store)])].map(storeName=>'<article class="card store-card"><h3>'+E(storeName)+'</h3>'+
              ranked.filter(x=>x.offer.store===storeName).map(x=>offerRow(x.offer,'<p><strong>'+(x.totalCents===ranked[0].totalCents?'本來源組最低估價 · ':'')+E(x.packs.toString())+' 包，NT$ '+E(totalText(x.totalCents))+'</strong> · 約 NT$ '+E(x.unitPrice.toFixed(2))+'／'+E(chosen)+'</p>')).join('')+
              excluded.filter(o=>o.store===storeName).map(o=>offerRow(o,'<p class="muted">缺貨或非 TWD，不列入估價排名。</p>')).join('')+'</article>').join('')+'</div>':'<p>沒有符合的可估價報價。</p>')+'</section>';
        }).join('');
      };
      root.innerHTML=heading(14,name)+notice+'<div class="bar"><a href="#13" class="action">回賣場比價</a><a href="#12" class="action">回採買清單</a><a href="#15/'+E(encodeURIComponent(name))+'" class="action">查詢營養</a></div>'+
        (!rows.length?'<div class="card">沒有完全同名的報價，無法估價。</div>':'<form id="quote-form" class="card form"><h2>'+E(name)+'・採買需求</h2><div class="filter-grid"><label>需求數量<input type="number" name="quantity" required step="0.001" min="0.001" max="999999" value="'+E(qty)+'"></label><label>單位<select name="unit" required>'+(!units.includes(chosen)?'<option value="" selected>請選擇符合的單位（原需求 '+E(chosen)+'）</option>':'')+units.map(u=>'<option value="'+E(u)+'" '+(u===chosen?'selected':'')+'>'+E(u)+'</option>').join('')+'</select></label><button type="submit">重新估價</button></div><p class="muted">只比較同名、相容單位商品；克／公斤、毫升／公升可換算，其他單位須相同。更改需求單位時請確認數量，估價採整包進位，不包含運費、折扣或其他商品。</p>'+errorBlock+'</form><div id="quote-results"></div>');
      if(rows.length){
        renderQuotes();
        bindForm('quote-form',async(f,alive)=>{const q=quantity(value(f,'quantity')),u=value(f,'unit');if(!units.includes(u))throw Error('請選擇有效單位');if(alive()){qty=q;chosen=u;prefill(name,q,u);renderQuotes();}});
      }
    }catch(e){failure(14,n,e);}
  }
  return {show,product,prefill,selectBasket,basket,reset};
}
