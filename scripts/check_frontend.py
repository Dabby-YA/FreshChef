"""離線前端純邏輯驗收（Node.js >=22.13）；不是 Vite build 或瀏覽器 E2E。"""
from pathlib import Path
import subprocess
import tempfile
import json

ROOT=Path(__file__).resolve().parents[1]
script=r'''
import {readFileSync,writeFileSync} from 'node:fs';
import {stripTypeScriptTypes} from 'node:module';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const src=process.argv[1],out=process.argv[2];
for(const n of ['api','common','inventory','dashboard','household','notifications','recognition','recipes','market_rules','shopping','market','nutrition','meal_plans','admin_prices']){
  const plain=stripTypeScriptTypes(readFileSync(join(src,n+'.ts'),'utf8'),{mode:'transform'})
    .replace(/^import\s+['"][^'"]+\.css['"];?\s*$/gm,'')
    .replace(/from ['"](\.\/[\w-]+)['"]/g,"from '$1.mjs'");
  writeFileSync(join(out,n+'.mjs'),plain);
}
const {listQuery,formPayload,expiryCaption,canApplyEstimate,matchesExpirySource}=await import(pathToFileURL(join(out,'inventory.mjs')));
const {servingsPayload,memberPayload,changedFields}=await import(pathToFileURL(join(out,'household.mjs')));
const {notificationQuery}=await import(pathToFileURL(join(out,'notifications.mjs')));
const {recognitionForm,reviewRows,reviewValues,confidenceText,changeReviewName}=await import(pathToFileURL(join(out,'recognition.mjs')));
const {recipePayload,completionPayload,usable,recipeShoppingPayload,ratingPayload}=await import(pathToFileURL(join(out,'recipes.mjs')));
const {weekDates}=await import(pathToFileURL(join(out,'dashboard.mjs')));
const {api,setToken,token,onUnauthorized}=await import(pathToFileURL(join(out,'api.mjs')));
const {escape,errorText}=await import(pathToFileURL(join(out,'common.mjs')));
assert.equal(escape('<img onerror="x">&'), '&lt;img onerror=&quot;x&quot;&gt;&amp;');
console.log('PASS 動態 HTML 特殊字元跳脫');
assert.equal(weekDates(0,'2026-12-12').join(','),'2026-12-07,2026-12-08,2026-12-09,2026-12-10,2026-12-11,2026-12-12,2026-12-13');
console.log('PASS 週一至週日日期');
const q=new URL('https://example.invalid'+listQuery({days:'1',sort_by:'status',order:'asc',include_depleted:false,keyword:'蛋 & 菜',category_id:'1',storage:'frozen',status:'depleted'})).searchParams;
assert.equal(q.get('include_depleted'),'true');assert.equal(q.get('keyword'),'蛋 & 菜');
console.log('PASS 庫存查詢條件');
assert.equal(canApplyEstimate('2026-12-13','label'),false);
assert.equal(canApplyEstimate('2026-12-13','unknown'),false);
assert.equal(canApplyEstimate('2026-12-13','estimated'),true);
assert.equal(canApplyEstimate('','unknown'),true);
assert.equal(expiryCaption({expiry_date:'2026-12-13',expiry_source:'estimated'}),'估算提醒日：2026-12-13');
assert.equal(expiryCaption({expiry_date:null,expiry_source:'unknown'}),'效期未知');
assert.equal(matchesExpirySource({},'unknown'),true);
assert.equal(matchesExpirySource({expiry_source:'estimated'},'label'),false);
assert.equal(matchesExpirySource({expiry_source:'estimated'},''),true);
console.log('PASS Batch21 提醒日來源、篩選及禁止覆蓋標示日期');
const f=new FormData();f.set('name','蛋');f.set('storage','frozen');f.set('expiry_source','label');f.set('expiry_date','2026-12-13');f.append('category_ids','2');f.append('category_ids','1');
const original={name:'蛋',storage:'refrigerated',category_ids:[1,2],catalog_id:null,expiry_date:'2026-12-13',expiry_source:'label',notes:''};
assert.deepEqual(formPayload(f,original,null),{storage:'frozen'});
console.log('PASS PATCH 僅送差異、不改有效日期');
const sf=new FormData();sf.set('servings','12');assert.deepEqual(servingsPayload(sf),{servings:12});
for(const v of ['','0','13','2.5','1e1']){sf.set('servings',v);assert.throws(()=>servingsPayload(sf));}
console.log('PASS 家庭預設人數限制');
const mf=new FormData();mf.set('name',' 家人 ');mf.set('allergens',' 牛奶\n牛奶\n花生 ');mf.set('avoid_foods','');mf.set('notes','備註');
const draft=memberPayload(mf);assert.deepEqual(draft,{name:'家人',notes:'備註',allergens:['牛奶','花生'],avoid_foods:[],dislikes:[]});
console.log('PASS 飲食限制分行、去重與空陣列');
assert.deepEqual(changedFields({...draft,allergens:[]},{id:1,...draft}),{allergens:[]});
assert.deepEqual(changedFields(draft,{id:2,...draft}),{});
console.log('PASS 家庭 PATCH 欄位差異');
assert.equal(notificationQuery('5',true),'/notifications?days=5&unread_only=true');
assert.equal(notificationQuery('1',false),'/notifications?days=1&unread_only=false');
console.log('PASS 通知查詢篩選');
const rf=new FormData();rf.set('file',new File(['test'],'x.png',{type:'image/png'}));rf.set('mode','receipt');assert.throws(()=>recognitionForm(rf));rf.set('consent','on');
const upload=recognitionForm(rf);assert.equal(upload.mode,'receipt');assert.deepEqual([...upload.data.keys()],['file']);
console.log('PASS 辨識圖片告知與單一 multipart 檔案');
assert.equal(confidenceText(null),'模型未提供信心度');
assert.equal(confidenceText(undefined),'模型未提供信心度');
assert.equal(confidenceText(0),'模型自評 0%（未校準）');
const rr=reviewRows([{name:'雞蛋',confidence:null,alternatives:['鴨蛋'],expiry_date:'2026-12-30'},{name:'高麗菜',confidence:0.5,alternatives:[],expiry_date:null}]);
assert.deepEqual(reviewValues(rr[0]),{name:'雞蛋',expiry_date:null});
rr[0].useLabel=true;assert.equal(reviewValues(rr[0]).expiry_date,'2026-12-30');
changeReviewName(rr[0],'鴨蛋');assert.equal(rr[0].useLabel,false);
assert.deepEqual(reviewValues(rr[0]),{name:'鴨蛋',expiry_date:null});
rr[0].state='saved';assert.throws(()=>reviewValues(rr[0]));
rr[1].state='skipped';assert.throws(()=>reviewValues(rr[1]));
const camera=new FormData();camera.set('camera',new File(['test'],'camera.jpg',{type:'image/jpeg'}));camera.set('mode','food');camera.set('consent','on');
assert.equal(recognitionForm(camera).data.get('file').name,'camera.jpg');
camera.set('file',new File(['duplicate'],'x.png',{type:'image/png'}));assert.throws(()=>recognitionForm(camera));
console.log('PASS Batch22 無虛構信心度、修正與日期核對、逐項狀態、手機單張照片');
const rec=new FormData();rec.set('servings','4');rec.set('count','3');rec.set('difficulty','easy');rec.set('consent','on');rec.append('ingredient_ids','1');rec.append('ingredient_ids','1');rec.set('exclude_dislikes','on');
assert.deepEqual(recipePayload(rec),{servings:4,count:3,difficulty:'easy',ingredient_ids:[1],kitchenware_ids:[],member_ids:[],cuisine_codes:[],method_codes:[],exclude_dislikes:true,allow_missing:false,prioritize_expiring:false,use_preferences:false});
rec.set('use_preferences','on');assert.equal(recipePayload(rec).use_preferences,true);rec.delete('use_preferences');
console.log('PASS 推薦選擇、人數、難度及布林值');
rec.append('cuisine_codes','japanese');rec.append('cuisine_codes','thai');rec.append('method_codes','steam');
assert.deepEqual(recipePayload(rec).cuisine_codes,['japanese','thai']);
assert.deepEqual(recipePayload(rec).method_codes,['steam']);
rec.append('method_codes','not_a_method');assert.throws(()=>recipePayload(rec));rec.delete('method_codes');
console.log('PASS Batch17 菜系及烹調方式複選、非法值拒絕');
assert.equal(usable({stock_status:'remaining',status:'unknown',expiry_date:null}),false);
assert.equal(usable({stock_status:'remaining',status:'expired',expiry_date:'2026-12-11'}),false);
assert.equal(usable({stock_status:'remaining',status:'expiring',expiry_date:'2026-12-13'}),true);
console.log('PASS 排除未知效期、過期及用完食材');
const comp=new FormData();comp.set('status-1','unused');comp.set('status-2','remaining');comp.set('status-3','depleted');
const eligible=[{id:1},{id:2},{id:3}],req='123e4567-e89b-42d3-a456-426614174000';
assert.deepEqual(completionPayload(comp,eligible,req),{request_id:req,consumptions:[{ingredient_id:2,stock_status:'remaining'},{ingredient_id:3,stock_status:'depleted'}]});
comp.set('status-2','unused');comp.set('status-3','unused');assert.throws(()=>completionPayload(comp,eligible,req));
console.log('PASS 未使用食材不異動與 UUID 保留');
const stars=new FormData();assert.deepEqual(ratingPayload(stars),{rating:null});
for(const v of ['1','2','3','4','5']){stars.set('rating',v);assert.deepEqual(ratingPayload(stars),{rating:Number(v)});}
for(const v of ['0','6','3.5','01','true',' 1']){stars.set('rating',v);assert.throws(()=>ratingPayload(stars));}
stars.set('rating','');assert.deepEqual(ratingPayload(stars),{rating:null});
comp.set('status-2','remaining');comp.set('rating','5');
assert.deepEqual(completionPayload(comp,eligible,req),{request_id:req,consumptions:[{ingredient_id:2,stock_status:'remaining'}],rating:5});
comp.set('rating','');assert.equal('rating' in completionPayload(comp,eligible,req),false);
console.log('PASS Batch19 1～5 星、未評價、完成請求保留星級與舊 UUID 相容');


const {shoppingPayload,shoppingChanges}=await import(pathToFileURL(join(out,'shopping.mjs')));
const {priceQuery,quoteMath,quotesFor,totalText,safeSource,quantity,combineBasket,basketQuantity,basketCompare,basketLowest,compatibleUnit,normalizedQuantity,quoteUnits}=await import(pathToFileURL(join(out,'market_rules.mjs')));
const sh=new FormData();sh.set('name',' 雞蛋 ');sh.set('quantity','3.125');sh.set('unit',' 顆 ');
const shopping=shoppingPayload(sh);assert.deepEqual(shopping,{name:'雞蛋',quantity:3.125,unit:'顆',checked:false});
for(const q of ['0','-1','1.1234','1000000','1e3'])assert.throws(()=>quantity(q));
console.log('PASS 採買輸入、精度與上限');
assert.deepEqual(shoppingChanges({...shopping,checked:true},{...shopping,id:1}),{checked:true});
assert.deepEqual(shoppingChanges(shopping,{...shopping,id:1}),{});
console.log('PASS 採買 PATCH 只送差異');
const missing=new FormData();missing.append('missing','0');missing.set('missing-qty-0','2.75');
const recipe={id:7,ingredients:[{name:'雞蛋',unit:'顆',available:false},{name:'番茄',unit:'顆',available:true}]};
assert.deepEqual(recipeShoppingPayload(recipe,missing),{recipe_id:7,items:[{name:'雞蛋',unit:'顆',quantity:2.75,checked:false}]});
missing.append('missing','1');missing.set('missing-qty-1','1');assert.throws(()=>recipeShoppingPayload(recipe,missing));
console.log('PASS 食譜缺料確認，不允許非缺料');
const price=new URL('https://example.invalid'+priceQuery('蛋 & 菜','全聯')).searchParams;
assert.equal(price.get('keyword'),'蛋 & 菜');assert.equal(price.get('store'),'全聯');assert.throws(()=>priceQuery('','random'));
console.log('PASS 公開比價查詢與 URL 編碼');
const offer={product_name:'雞蛋',unit:'顆',currency:'TWD',price:65,package_quantity:10,source_type:'demo',availability:'unknown',store:'全聯'};
assert.equal(quoteMath(offer,11).packs,2n);assert.equal(quoteMath(offer,11).totalCents,13000n);
assert.equal(quoteMath({...offer,package_quantity:0.1},0.3).packs,3n);
assert.equal(quoteMath({...offer,package_quantity:0.001,price:999999},999999).totalCents,99999800000100000n);
assert.equal(totalText(13000n),'130.00');
console.log('PASS 整包進位及大數精確金額');
assert.equal(quotesFor([offer,{...offer,source_type:'verified',price:1},{...offer,unit:'盒'},{...offer,availability:'out_of_stock'}],'雞蛋','顆',11,'demo').length,1);
assert.equal(safeSource('javascript:alert(1)'),null);assert.equal(safeSource('https://u:p@example.invalid'),null);
assert.equal(safeSource('https://example.invalid/p'),'https://example.invalid/p');
console.log('PASS 來源分組、單位與缺貨限制及安全連結');
const cart=[{name:'雞蛋',unit:'顆',quantity:5},{name:'雞蛋',unit:'顆',quantity:6},{name:'牛番茄',unit:'克',quantity:501}];
const grouped=combineBasket(cart);
assert.deepEqual(grouped,[{name:'雞蛋',unit:'顆',amount:11000n},{name:'牛番茄',unit:'克',amount:501000n}]);
assert.equal(basketQuantity(123450n),'123.45');
assert.equal(combineBasket([{name:'雞蛋',unit:'顆',quantity:999999},{name:'雞蛋',unit:'顆',quantity:999999}])[0].amount,1999998000n);
assert.equal(combineBasket([...cart,{name:'雞蛋',unit:'盒',quantity:1}]).length,3);
console.log('PASS Batch18 同名同單位合併需求與精確數量');
const tomato={...offer,product_name:'牛番茄',unit:'克',package_quantity:500,price:65};
const basketOffers=[offer,tomato,{...offer,price:1,availability:'out_of_stock'},{...offer,price:60,availability:'in_stock'},
  {...offer,store:'家樂福',price:1},{...tomato,store:'家樂福',unit:'包',price:1},
  {...offer,store:'愛買',currency:'USD',price:1},{...tomato,store:'愛買',availability:'out_of_stock'},
  {...offer,source_type:'verified',price:1},{...tomato,source_type:'verified',store:'好市多',price:1}];
const cards=basketCompare(cart,basketOffers);
const group=(store,source='demo')=>cards.find(c=>c.store===store).groups.find(g=>g.source===source);
assert.equal(cards.length,5);
assert.equal(group('全聯').total,25000n);
assert.equal(group('全聯').complete,true);
assert.equal(group('全聯').unknown,true);
assert.equal(group('全聯').rows[0].quote.packs,2n);
assert.equal(group('家樂福').complete,false);
assert.equal(group('家樂福').rows[1].reason,'單位不相容（不推測換算）');
assert.equal(group('愛買').rows[0].reason,'非 TWD 報價');
assert.equal(group('愛買').rows[1].reason,'觀測為缺貨');
assert.equal(group('大全聯').rows[0].reason,'無同名報價');
assert.equal(basketLowest(cards,'demo'),25000n);
assert.equal(basketLowest(cards,'verified'),null);
assert.equal(basketLowest(basketCompare(cart,[]),'demo'),null);
assert.equal(basketCompare(cart,[{...offer,price:1,product_name:'雞蛋盒'}])[0].groups.length,0);
assert.equal(basketCompare([{name:'雞蛋',unit:'顆',quantity:999999},{name:'雞蛋',unit:'顆',quantity:999999}],[offer])[0].groups[0].rows[0].quote.packs,200000n);
console.log('PASS Batch18 賣場完整整包估價、部分估價、缺貨、單位及來源分離');
const mixed=[{name:'牛番茄',unit:'g',quantity:520},{name:'牛番茄',unit:'kg',quantity:0.521}];
assert.deepEqual(combineBasket(mixed),[{name:'牛番茄',unit:'克',amount:1041000n}]);
assert.deepEqual(combineBasket([{...mixed[0]},{...mixed[1],unit:'g',quantity:521}]),combineBasket(mixed));
for(const u of ['g','G','克','公克','kg','KG','公斤','千克'])assert.equal(compatibleUnit(u,'克'),true);
for(const u of ['ml','mL','毫升','cc','L','l','公升','升'])assert.equal(compatibleUnit(u,'毫升'),true);
for(const u of ['顆','份','包','斤','毫升','gallon'])assert.equal(compatibleUnit(u,'克'),false);
assert.equal(compatibleUnit('盒','盒'),true);
assert.equal(compatibleUnit('盒','包'),false);
assert.deepEqual(normalizedQuantity(0.001,'kg'),{unit:'克',amount:1000n});
assert.deepEqual(normalizedQuantity(0.001,'g'),{unit:'克',amount:1n});
assert.deepEqual(combineBasket([{name:'水',unit:'ml',quantity:250},{name:'水',unit:'L',quantity:1.25}]),[{name:'水',unit:'毫升',amount:1500000n}]);
assert.equal(combineBasket([...mixed,{name:'牛番茄',unit:'顆',quantity:1},{name:'牛番茄',unit:'ml',quantity:1}]).length,3);
assert.equal(quoteMath(tomato,0.5,'kg').packs,1n);
assert.equal(quoteMath(tomato,0.501,'kg').packs,2n);
assert.equal(quoteMath(tomato,500.001,'g').packs,2n);
assert.equal(quoteMath({...tomato,unit:'kg',package_quantity:0.5},500,'g').totalCents,6500n);
assert.equal(quoteMath(tomato,1,'kg').unitPrice,130);
assert.equal(quoteMath(tomato,500,'g').unitPrice,0.13);
assert.throws(()=>quoteMath(tomato,1,'顆'));
assert.throws(()=>quoteMath(tomato,1,'ml'));
assert.equal(quotesFor([tomato],'牛番茄','g',520,'demo')[0].totalCents,13000n);
assert.equal(quoteUnits(['克'],'公克').includes('公克'),true);
assert.equal(quoteUnits(['克'],'顆').includes('顆'),false);
const metricOffers=[tomato,{...tomato,store:'家樂福',price:62.4,unit:'kg',package_quantity:0.5},{...tomato,store:'愛買',price:67.6},{...tomato,store:'大全聯',price:59.8},{...tomato,store:'好市多',price:117,package_quantity:1000},{...tomato,price:1,source_type:'verified'}];
const metricCards=basketCompare(mixed,metricOffers);
assert.deepEqual(metricCards.map(c=>c.groups.find(g=>g.source==='demo').total),[19500n,18720n,20280n,17940n,23400n]);
assert.equal(basketLowest(metricCards,'demo'),17940n);
assert.equal(basketLowest(metricCards,'verified'),300n);
assert.equal(basketCompare(mixed,[{...tomato,unit:'包'}])[0].groups[0].rows[0].quote,null);
assert.equal(quoteMath({...tomato,unit:'L',package_quantity:0.5},501,'ml').packs,2n);
console.log('PASS Batch18.1 公制別名、跨公制整包進位、容量與重量隔離、五賣場估價');



const {nutritionQuery,nutrientText}=await import(pathToFileURL(join(out,'nutrition.mjs')));
const {planPayload,displayWeek,planID,planShoppingPayload,difference,hasDemo}=await import(pathToFileURL(join(out,'meal_plans.mjs')));
assert.equal(new URL('https://example.invalid'+nutritionQuery('番茄 & 蛋')).searchParams.get('q'),'番茄 & 蛋');
assert.throws(()=>nutritionQuery(' '));assert.equal(nutrientText(null,'g'),'未提供');assert.equal(nutrientText(0,'g'),'0 g');
console.log('PASS 營養查詢、缺值不等於零');
const pf=new FormData();pf.set('budget','1000000.00');pf.set('people','12');assert.deepEqual(planPayload(pf),{budget:1000000,people:12,use_preferences:false});
pf.set('use_preferences','on');assert.equal(planPayload(pf).use_preferences,true);pf.delete('use_preferences');
for(const v of ['0.99','1000000.01','1.001','1e3','-1']){pf.set('budget',v);assert.throws(()=>planPayload(pf));}
pf.set('budget','200.10');pf.set('people','2.5');assert.throws(()=>planPayload(pf));
console.log('PASS 七晚餐預算及人數（含上限）');
assert.equal(displayWeek('2026-12-12'),'2026-12-07');assert.throws(()=>displayWeek('2026-02-30'));assert.throws(()=>displayWeek('invalid'));
assert.equal(planID('15'),15);assert.throws(()=>planID('0'));assert.throws(()=>planID('1e2'));
console.log('PASS 顯示週和計畫 ID');
const weekly={id:1,budget:1500,estimated_total:1220.64,purchases:[{name:'雞蛋',unit:'顆',quantity:10,offer:{source_type:'demo'}}]};
const wf=new FormData();wf.append('purchase','0');wf.set('quantity-0','11.5');
assert.deepEqual(planShoppingPayload(weekly,wf),{items:[{name:'雞蛋',unit:'顆',quantity:11.5,checked:false}]});
assert.equal(difference(weekly),279.36);assert.equal(hasDemo(weekly),true);
wf.append('purchase','1');assert.throws(()=>planShoppingPayload(weekly,wf));
console.log('PASS 週採買確認、預算差額及展示來源');

const {toDraft,emptyDraft,demoPayload,demoSignature}=await import(pathToFileURL(join(out,'admin_prices.mjs')));
const baseDemo={store:'全聯',product_name:'測試蛋',price:12.34,currency:'TWD',package_quantity:2.125,unit:'顆',source_type:'demo',source_url:null,observed_at:null,availability:'unknown'};
const priceDraft=toDraft(baseDemo);
assert.deepEqual(demoPayload([priceDraft]),{offers:[baseDemo]});
assert.equal(emptyDraft().availability,'unknown');
assert.throws(()=>toDraft({...baseDemo,source_type:'verified',source_url:'https://example.invalid',observed_at:'2026-12-12T00:00:00Z'}));
assert.throws(()=>demoPayload([{...priceDraft,source_type:'verified'}]));
console.log('PASS 展示草稿、完整十欄及禁止轉換正式報價');
for(const r of [{...priceDraft,price:'0.001'},{...priceDraft,package_quantity:'1.0001'},{...priceDraft,store:'其他'},{...priceDraft,availability:'invalid'},{...priceDraft,unit:''}])assert.throws(()=>demoPayload([r]));
assert.throws(()=>demoPayload([priceDraft,{...priceDraft,product_name:' 測試蛋 ',price:'99'}]));
console.log('PASS 管理者報價精度、枚舉與唯一鍵');
assert.deepEqual(demoPayload([]),{offers:[]});
const many=Array.from({length:501},(_,i)=>({...priceDraft,product_name:'TEST-'+i}));
assert.equal(demoPayload(many.slice(0,500)).offers.length,500);assert.throws(()=>demoPayload(many));
console.log('PASS 清單 0～500 筆邊界');
const second={...baseDemo,product_name:'B'};
assert.equal(demoSignature([baseDemo,second]),demoSignature([second,baseDemo]));
assert.equal(demoSignature([baseDemo]),demoSignature([baseDemo,{...second,source_type:'verified'}]));
assert.notEqual(demoSignature([baseDemo]),demoSignature([{...baseDemo,price:1}]));
console.log('PASS 報價草稿伺服器變更預檢');
const storage=new Map();

globalThis.sessionStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)};
setToken('member','member-token');setToken('admin','admin-token');
let captured;
globalThis.fetch=async(url,opts)=>{captured={url,opts};return new Response(JSON.stringify({success:true,data:{}}),{status:200});};
await api('member','/kitchenware/1/ownership',{method:'PUT',data:{owned:true}});
assert.equal(captured.url,'/api/v1/kitchenware/1/ownership');assert.equal(captured.opts.method,'PUT');
assert.equal(captured.opts.headers.get('Authorization'),'Bearer member-token');
await api('member','/shopping/prices',{auth:false});assert.equal(captured.opts.headers.get('Authorization'),null);
await api('admin','/admin/price-offers',{method:'PUT',data:demoPayload([priceDraft])});
assert.equal(captured.opts.headers.get('Authorization'),'Bearer admin-token');assert.equal(captured.opts.method,'PUT');
await api('admin','/admin/tools/1',{method:'DELETE'});
assert.equal(captured.opts.headers.get('Authorization'),'Bearer admin-token');assert.equal(captured.opts.method,'DELETE');
await assert.rejects(()=>api('member','/admin/tools'));
console.log('PASS PUT/DELETE 與會員/管理者憑證隔離');
let called=0;onUnauthorized('member',()=>called++);
globalThis.fetch=async()=>new Response(JSON.stringify({success:false,error:{message:'expired'}}),{status:401});
await assert.rejects(()=>api('member','/ingredients'));assert.equal(token('member'),null);assert.equal(token('admin'),'admin-token');assert.equal(called,1);
console.log('PASS 401 僅清除對應身分');
const {createMarket}=await import(pathToFileURL(join(out,'market.mjs')));
const mockRoot={innerHTML:''};
const mockNode={onclick:null,textContent:''};
globalThis.document={getElementById:()=>mockNode};
let requests=[];
globalThis.fetch=async(url,opts)=>{requests.push({url,opts});return new Response(JSON.stringify({success:true,data:basketOffers}),{status:200});};
const market=createMarket({root:mockRoot,heading:(_,sub)=>sub,go:()=>{},active:()=>true,bindForm:()=>{},toast:()=>{}});
market.selectBasket(cart);
await market.basket(1);
assert.equal(requests.length,1);
assert.equal(requests[0].url,'/api/v1/shopping/prices');
assert.equal(requests[0].opts.headers.get('Authorization'),null);
assert.match(mockRoot.innerHTML,/id="basket-results"/);
assert.match(mockRoot.innerHTML,/data-store="全聯"/);
assert.match(mockRoot.innerHTML,/完整估價 NT\$ 250.00/);
assert.match(mockRoot.innerHTML,/部分估價 NT\$ 2.00/);
assert.equal((mockRoot.innerHTML.match(/本來源組最低完整估價/g)||[]).length,1);
market.reset();
await market.basket(2);
assert.match(mockRoot.innerHTML,/目前沒有比價選取項目/);
assert.equal(requests.length,1);
await market.show(3);
assert.match(mockRoot.innerHTML,/class="card store-card"><h2>全聯/);
assert.match(mockRoot.innerHTML,/商品詳細・整包估價/);
console.log('PASS Batch18 合成 DOM 賣場分組、比價單次公開 GET、無會員憑證與重設');

const rid='a'.repeat(32);
globalThis.fetch=async()=>new Response(JSON.stringify({success:false,error:{message:'error'}}),{status:500,headers:{'X-Request-ID':rid}});
await assert.rejects(()=>api('admin','/admin/system-status'),e=>e.requestId===rid&&errorText(e).includes(rid));
globalThis.fetch=async()=>new Response(JSON.stringify({success:false,error:{message:'error'}}),{status:500,headers:{'X-Request-ID':'UNTRUSTED'}});
await assert.rejects(()=>api('admin','/admin/system-status'),e=>e.requestId===undefined&&!errorText(e).includes('UNTRUSTED'));
console.log('PASS 請求編號只能顯示伺服器產生的格式');
'''
if __name__=="__main__":
    with tempfile.TemporaryDirectory() as temp:
        subprocess.run(["node","--input-type=module","-e",script,str(ROOT/"frontend/src"),temp],check=True)
