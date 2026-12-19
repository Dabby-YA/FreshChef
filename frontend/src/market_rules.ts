/** 比價以千分位數量、分為單位計算，避免浮點數造成多買一包。 */
export interface PriceOffer {
  store:string;product_name:string;price:number;currency:string;package_quantity:number;unit:string;
  source_type:'demo'|'verified';source_url:string|null;observed_at:string|null;availability:'in_stock'|'out_of_stock'|'unknown';
}
export const marketStores=['全聯','家樂福','愛買','大全聯','好市多'] as const;
export function scaled(v:unknown,places:number):bigint {
  const s=String(v).trim();
  if(!/^\d+(?:\.\d+)?$/.test(s)||s.length>40)throw Error('請輸入有效正數');
  const [a,b='']=s.split('.');
  if(b.replace(/0+$/,'').length>places)throw Error('數量精度不符');
  const factor=10n**BigInt(places),n=BigInt(a)*factor+BigInt(b.slice(0,places).padEnd(places,'0'));
  if(n<=0n||n>999999n*factor)throw Error('數值必須大於 0 且不超過 999999');
  return n;
}
export function quantity(v:unknown){return Number(scaled(v,3))/1000;}
export function cleanText(v:unknown,max:number){const s=String(v??'').trim();if(!s||Array.from(s).length>max||s.includes('\0'))throw Error('文字欄位長度不合法');return s;}
export function priceQuery(keyword='',store=''){
  const q=new URLSearchParams();
  if(keyword.trim())q.set('keyword',cleanText(keyword,80));
  if(store){if(!marketStores.some(s=>s===store))throw Error('賣場不合法');q.set('store',store);}
  return '/shopping/prices'+(q.size?'?'+q.toString():'');
}
/** Batch18.1：只轉換明確的公制質量/容量單位；其他單位精確相等才相容。
 * 使用千分之一克/毫升的整數；不以密度、商品名稱或包裝推測換算。
 */
const metricUnits=new Map<string,{base:string;factor:bigint}>([
  ...['g','克','公克'].map(k=>[k,{base:'克',factor:1n}] as const),
  ...['kg','公斤','千克'].map(k=>[k,{base:'克',factor:1000n}] as const),
  ...['ml','毫升','cc'].map(k=>[k,{base:'毫升',factor:1n}] as const),
  ...['l','公升','升'].map(k=>[k,{base:'毫升',factor:1000n}] as const),
]);
export function unitScale(unit:string){
  const raw=cleanText(unit,30);
  return metricUnits.get(raw.toLowerCase())??{base:raw,factor:1n};
}
export function compatibleUnit(a:string,b:string){return unitScale(a).base===unitScale(b).base;}
export function normalizedQuantity(v:unknown,unit:string){
  const {base,factor}=unitScale(unit);
  return {unit:base,amount:scaled(v,3)*factor};
}
/** 手動估價可選既有報價單位及已知相容的常用公制單位；保留採買原始需求單位。 */
export function quoteUnits(units:readonly string[],preferred?:string){
  const result=new Set(units);
  if(units.some(u=>unitScale(u).base==='克'))for(const u of ['克','g','公斤','kg'])result.add(u);
  if(units.some(u=>unitScale(u).base==='毫升'))for(const u of ['毫升','ml','公升','L'])result.add(u);
  if(preferred&&units.some(u=>compatibleUnit(u,preferred)))result.add(preferred);
  return [...result];
}
export function quoteMath(o:PriceOffer,need:unknown,needUnit=o.unit){
  if(!compatibleUnit(o.unit,needUnit))throw Error('單位不相容');
  const n=normalizedQuantity(need,needUnit).amount,p=normalizedQuantity(o.package_quantity,o.unit).amount,c=scaled(o.price,2);
  const packs=(n+p-1n)/p;
  return {offer:o,packs,totalCents:packs*c,unitPrice:Number(c)*10*Number(unitScale(needUnit).factor)/Number(p)};
}
export function quotesFor(offers:PriceOffer[],name:string,unit:string,need:unknown,source:PriceOffer['source_type']){
  return offers.filter(o=>o.product_name===name&&compatibleUnit(o.unit,unit)&&o.currency==='TWD'&&o.source_type===source&&o.availability!=='out_of_stock')
    .map(o=>quoteMath(o,need,unit)).sort((a,b)=>a.totalCents<b.totalCents?-1:a.totalCents>b.totalCents?1:a.unitPrice-b.unitPrice||a.offer.store.localeCompare(b.offer.store));
}
export function totalText(c:bigint){return (c/100n).toLocaleString('zh-TW')+'.'+String(c%100n).padStart(2,'0');}
export function safeSource(v:unknown){if(typeof v!=='string')return null;try{const u=new URL(v);return (u.protocol==='https:'||u.protocol==='http:')&&!u.username&&!u.password?u.href:null;}catch{return null;}}
export const productPage=(name:string)=>'14/'+encodeURIComponent(name);

/** Batch18.1：同名相容單位先正規化、合併再進位；不異動採買清單。 */
export interface BasketItem {name:string;quantity:number;unit:string}
export interface BasketNeed {name:string;unit:string;amount:bigint}
export function combineBasket(items:readonly BasketItem[]):BasketNeed[]{
  const result=new Map<string,BasketNeed>();
  for(const item of items){
    const name=cleanText(item.name,80),{unit,amount}=normalizedQuantity(item.quantity,item.unit);
    const key=JSON.stringify([name,unit]),previous=result.get(key);
    result.set(key,{name,unit,amount:(previous?.amount??0n)+amount});
  }
  return [...result.values()];
}
export function basketQuantity(amount:bigint){
  const fraction=(amount%1000n).toString().padStart(3,'0').replace(/0+$/,'');
  return (amount/1000n).toString()+(fraction?'.'+fraction:'');
}
export function basketCompare(items:readonly BasketItem[],offers:PriceOffer[]){
  const needs=combineBasket(items);
  const sources=(['verified','demo'] as const).filter(s=>offers.some(o=>o.source_type===s&&needs.some(n=>n.name===o.product_name)));
  return marketStores.map(store=>({store,groups:sources.map(source=>{
    const rows=needs.map(need=>{
      const matching=offers.filter(o=>o.store===store&&o.source_type===source&&o.product_name===need.name);
      const units=matching.filter(o=>compatibleUnit(o.unit,need.unit));
      const currency=units.filter(o=>o.currency==='TWD');
      const candidates=currency.filter(o=>o.availability!=='out_of_stock').map(offer=>{
        const p=normalizedQuantity(offer.package_quantity,offer.unit).amount,packs=(need.amount+p-1n)/p;
        return {offer,packs,totalCents:packs*scaled(offer.price,2)};
      }).sort((a,b)=>a.totalCents<b.totalCents?-1:a.totalCents>b.totalCents?1:
        Number(a.offer.availability==='unknown')-Number(b.offer.availability==='unknown'));
      const quote=candidates[0]??null;
      const reason=quote?'':!matching.length?'無同名報價':!units.length?'單位不相容（不推測換算）':!currency.length?'非 TWD 報價':'觀測為缺貨';
      return {need,quote,reason};
    });
    const covered=rows.filter(r=>r.quote!==null).length;
    const total=rows.reduce((sum,r)=>sum+(r.quote?.totalCents??0n),0n);
    const unknown=rows.some(r=>r.quote?.offer.availability==='unknown');
    return {source,rows,covered,total,complete:needs.length>0&&covered===needs.length,unknown};
  })}));
}
export function basketLowest(cards:ReturnType<typeof basketCompare>,source:PriceOffer['source_type']):bigint|null{
  const complete=cards.flatMap(c=>c.groups.filter(g=>g.source===source&&g.complete).map(g=>g.total));
  return complete.reduce<bigint|null>((best,total)=>best===null||total<best?total:best,null);
}
