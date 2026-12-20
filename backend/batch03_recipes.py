"""Opt-in local Batch03 ranking pilot. The model never invents recipe content."""
import json
import os
import re
from datetime import timedelta
from urllib.request import Request, build_opener, ProxyHandler
from . import ai_provider
from .recipe_rules import validate_candidate, conflict, norm
from .recipe_classifications import CUISINES, METHODS
from .observability import observe_service
from .batch03_core import SYSTEM, check_output

MODEL = "freshchef-llm-batch03"
ENDPOINT = "http://127.0.0.1:8010/v1/chat/completions"
PROMPT_VERSION = "recipe-rank-batch03-pilot"
TARGET = ("127.0.0.1", 5435, "freshchef_batch17", "freshchef_app")
WARNING = "Batch03 合成示範食譜及份量未經人工食安審核，只供本機專題測試，請勿作為真實過敏或食安依據。"

# Explicit demo recipes derived from Batch01 candidate metadata; quantities and steps are
# demonstration extensions, not trained outputs or a reviewed food database.
def row(ident,title,cuisine,method,difficulty,tool,ingredients,allergens,minutes,steps):
    return dict(id=ident,title=title,cuisine=cuisine,method=method,difficulty=difficulty,
                tool=tool,ingredients=ingredients,allergens=allergens,minutes=minutes,steps=steps)
CATALOG = (
    row("R01","番茄炒蛋","taiwanese","stir_fry","easy","炒鍋",[("番茄",150,"克"),("雞蛋",2,"顆"),("食用油",5,"毫升"),("鹽",1,"克")],["蛋"],15,["番茄清洗切塊，雞蛋打散。","炒鍋加油，將蛋炒至凝固，加入番茄與鹽炒至全熟。"]),
    row("R02","蒜炒高麗菜","taiwanese","stir_fry","easy","炒鍋",[("高麗菜",150,"克"),("蒜頭",5,"克"),("食用油",5,"毫升"),("鹽",1,"克")],[],15,["高麗菜清洗切片，蒜頭切碎。","炒鍋加油炒香蒜頭，加入高麗菜與鹽炒熟。"]),
    row("R05","鹽烤鮭魚","japanese","bake","easy","烤箱",[("鮭魚",150,"克"),("鹽",1,"克"),("檸檬",20,"克")],["魚"],25,["鮭魚撒鹽，置於烤盤。","烤至魚肉中心完全熟透，搭配檸檬。"]),
    row("R06","日式煮南瓜","japanese","boil","easy","湯鍋",[("南瓜",200,"克"),("醬油",8,"毫升"),("味醂",8,"毫升"),("水",150,"毫升")],["大豆","小麥"],25,["南瓜洗淨切塊。","湯鍋加水、醬油及味醂，煮至南瓜軟熟。"]),
    row("R07","韓式泡菜炒飯","korean","stir_fry","easy","炒鍋",[("白飯",150,"克"),("泡菜",60,"克"),("雞蛋",1,"顆"),("食用油",5,"毫升")],["蛋","魚"],15,["先核對泡菜成分。","蛋與泡菜炒熟，加入白飯充分加熱炒勻。"]),
    row("R10","泰式打拋雞","thai","stir_fry","medium","炒鍋",[("雞絞肉",150,"克"),("九層塔",10,"克"),("辣椒",5,"克"),("魚露",5,"毫升"),("蒜頭",5,"克"),("食用油",5,"毫升")],["魚"],20,["蒜頭及辣椒切碎後以油炒香。","加入雞絞肉炒至全熟，再加入魚露與九層塔炒勻。"]),
    row("R12","椰香南瓜湯","thai","boil","easy","湯鍋",[("南瓜",180,"克"),("椰奶",100,"毫升"),("薑",5,"克"),("鹽",1,"克"),("水",150,"毫升")],[],25,["南瓜洗淨切塊，薑切片。","湯鍋加入水、南瓜及薑煮軟，加入椰奶和鹽加熱。"]),
    row("R14","麻婆豆腐","chinese","stew","medium","炒鍋",[("豆腐",150,"克"),("豬絞肉",80,"克"),("豆瓣醬",10,"克"),("蒜頭",5,"克"),("食用油",5,"毫升"),("水",80,"毫升")],["大豆","小麥"],25,["豆腐切塊，蒜頭切碎。","以油炒熟豬絞肉及蒜頭，加入豆瓣醬、豆腐和水燉至熱透。"]),
    row("R19","椒鹽炒杏鮑菇","taiwanese","stir_fry","easy","炒鍋",[("杏鮑菇",180,"克"),("食用油",5,"毫升"),("鹽",1,"克"),("胡椒",1,"克")],[],15,["杏鮑菇洗淨切片。","炒鍋加油炒至全熟，撒鹽及胡椒。"]),
    row("R20","味噌豆腐湯","japanese","boil","easy","湯鍋",[("豆腐",150,"克"),("味噌",10,"克"),("海帶芽",5,"克"),("水",250,"毫升")],["大豆"],20,["海帶芽依包裝處理。","水煮開後加入豆腐及海帶芽煮熟，加入味噌攪勻加熱。"]),
)
# The original Batch03 prompt uses Chinese catalog labels, not API codes.
DIFFICULTY = {"easy":"簡單","medium":"中等","hard":"困難"}

def enabled():
    mode = os.getenv("AI_RECIPE_PROVIDER","external")
    if mode not in ("external","batch03"):
        ai_provider.unavailable()
    return mode == "batch03"

def assert_local_target(url):
    if os.getenv("BATCH03_DEMO_ENABLED") != "1" or (url.host,url.port,url.database,url.username) != TARGET:
        ai_provider.unavailable()

def raw_recipe(entry,data,tools):
    tool = next((r for r in tools if norm(r["name"]) == norm(entry["tool"])),None)
    if tool is None:
        return None
    return dict(title=entry["title"], difficulty=entry["difficulty"], minutes=entry["minutes"],
                ingredients=[dict(name=n,quantity=q*data["servings"],unit=u) for n,q,u in entry["ingredients"]],
                steps=entry["steps"], kitchenware_ids=[tool["id"]], warnings=[WARNING],
                cuisine_codes=[entry["cuisine"]],method_codes=[entry["method"]])

def eligible(data,foods,tools,restrictions):
    result=[]
    # Catalog metadata is unreviewed: never recommend this pilot to a household
    # with a declared allergy. This is intentionally stricter than the external path.
    if any(r["kind"] == "allergen" for r in restrictions):
        return result
    for entry in CATALOG:
        raw=raw_recipe(entry,data,tools)
        if raw is None: continue
        kinds={"avoid","dislike"} if data["exclude_dislikes"] else set()
        if conflict(entry["allergens"],restrictions,kinds): continue
        if validate_candidate(raw,data,foods,tools,restrictions) is not None:
            result.append((entry,raw))
    return result

def revalidate(raw,data,foods,tools,restrictions):
    # Rebuild from server-owned catalog after inference; never trust echoed metadata.
    for entry,current in eligible(data,foods,tools,restrictions):
        if current==raw:
            return validate_candidate(current,data,foods,tools,restrictions)
    return None

def public(entry):
    return dict(id=entry["id"],title=entry["title"],cuisine=CUISINES[entry["cuisine"]],
                method=METHODS[entry["method"]],difficulty=DIFFICULTY[entry["difficulty"]],
                equipment=[entry["tool"]],ingredients=[n for n,_,_ in entry["ingredients"]],
                allergens=entry["allergens"])

def model_config():
    token=os.getenv("BATCH03_API_TOKEN","")
    if not re.fullmatch(r"[a-f0-9]{64}",token):
        ai_provider.unavailable()
    timeout=ai_provider.bounded_int("BATCH03_TIMEOUT_SECONDS",90,1,120)
    return token,timeout

def call_model(context):
    token,timeout=model_config()
    payload={"model":MODEL,"messages":[{"role":"system","content":SYSTEM},
            {"role":"user","content":json.dumps(context,ensure_ascii=False,separators=(",",":"))}],
            "max_tokens":220}
    try:
        req=Request(ENDPOINT,
            data=json.dumps(payload,ensure_ascii=False,allow_nan=False).encode("utf-8"),
            headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
        with observe_service("ai_text"):
            try:
                with build_opener(ProxyHandler({}),ai_provider.NoRedirect()).open(req,timeout=timeout) as response:
                    raw=response.read(ai_provider.MAX_RESPONSE+1)
                if len(raw)>ai_provider.MAX_RESPONSE: ai_provider.unavailable()
                choice=ai_provider.strict_json(raw)["choices"][0]
                if choice["finish_reason"]!="stop": ai_provider.unavailable()
                return ai_provider.strict_json(choice["message"]["content"])
            except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,RecursionError):
                ai_provider.unavailable()
    except (ValueError,TypeError):
        ai_provider.unavailable()

def verified_selection(context,prediction):
    """Accept only a model-selected eligible ID; derive inventory facts locally.

    The model is a selector, not the source of inventory facts. A structurally
    valid selection may misreport missing or expiring ingredients. Recompute
    those fields from the server-owned shortlist and snapshot, then run the
    original strict constraints validator again. Never substitute another ID
    or convert no_match, malformed output, or transport failure into success.
    """
    try:
        schema,safe,_=check_output(context,prediction)
        if not schema:
            ai_provider.unavailable()
        if safe:
            return prediction
        if prediction["status"]!="ok" or prediction["reason_code"]=="constraints_not_met":
            ai_provider.unavailable()
        entry=next((c for c in context["candidates"] if c["id"]==prediction["recipe_id"]),None)
        if entry is None:
            ai_provider.unavailable()
        names=set(entry["ingredients"])
        missing=sorted(names-set(context["inventory"]))
        used=sorted(names&set(context["expiring"]))
        corrected=dict(status="ok",recipe_id=entry["id"],
                       missing_ingredients=missing,used_expiring=used,
                       reason_code="expiry_priority" if used else "best_match")
        schema,safe,_=check_output(context,corrected)
        if not(schema and safe):
            ai_provider.unavailable()
        return corrected
    except (TypeError,ValueError,KeyError,AttributeError):
        ai_provider.unavailable()

def recommend_candidates(data,foods,tools,restrictions,today,*,predict=None,preferences=None):
    """Shortlist eligible entries, then genuinely use Batch03 for selection."""
    pool=eligible(data,foods,tools,restrictions)
    predict=predict or call_model
    if not pool: return {"recipes":[]},MODEL
    inventory_names={norm(f["name"]) for f in foods}
    urgent_names={norm(f["name"]) for f in foods if f["expiry_date"]<=today+timedelta(days=3)}
    names={n for e,_ in pool for n,_,_ in e["ingredients"]}
    inventory=sorted(n for n in names if norm(n) in inventory_names)
    urgent=sorted(n for n in inventory if norm(n) in urgent_names) if data["prioritize_expiring"] else []
    inv=set(inventory); exp=set(urgent)
    def priority(pair):
        e,_=pair
        ns={n for n,_,_ in e["ingredients"]}
        score=preferences.score(e["title"],(n for n,_,_ in e["ingredients"]),
                                (e["cuisine"],),(e["method"],)) if preferences is not None else 0
        return (-len(ns&exp),len(ns-inv),-score,e["id"])
    def model_context(shortlist):
        candidates=[public(e) for e,_ in shortlist]
        needed={n for p in candidates for n in p["ingredients"]}
        # Remove irrelevant inventory facts without changing eligibility,
        # missing ingredients or expiry priority for any offered candidate.
        return dict(inventory=sorted(inv&needed),expiring=sorted(exp&needed),
            cuisine=CUISINES[data["cuisine_codes"][0]] if len(data["cuisine_codes"])==1 else "不限",
            method=METHODS[data["method_codes"][0]] if len(data["method_codes"])==1 else "不限",
            difficulty=DIFFICULTY.get(data["difficulty"],"不限"),
            equipment=sorted({e["tool"] for e,_ in shortlist}),allergies=[],
            avoid=[],max_missing=max(len(set(p["ingredients"])-inv) for p in candidates) if data["allow_missing"] else 0,
            candidates=candidates)
    chosen=[]
    retry_used=False
    for _ in range(min(data["count"],len(pool))):
        ranked=sorted(pool,key=priority)
        shortlist=ranked[:4]
        # When peers at the best inventory/expiry priority differ in preference,
        # send the highest-scoring tier first, even when there are fewer than 4 peers.
        # Lower-rated dishes remain eligible for later rounds. The model must
        # still choose a valid candidate and can decline; never manufacture a hit.
        peers=[p for p in ranked if priority(p)[:2]==priority(ranked[0])[:2]]
        if len(peers)>1 and priority(peers[0])[2]!=priority(peers[-1])[2]:
            shortlist=[p for p in peers if priority(p)[2]==priority(peers[0])[2]][:4]
        # All personal restrictions are enforced before the local model; no private names sent.
        context=model_context(shortlist)
        prediction=verified_selection(context,predict(context))
        # Batch03 may falsely decline a multi-candidate context. Retry once per
        # request with the best already-eligible candidate, using real inference.
        # Never retry malformed/unsafe responses or transport failures.
        if prediction["status"]=="no_match" and len(shortlist)>1 and not retry_used:
            retry_used=True
            shortlist=shortlist[:1]
            context=model_context(shortlist)
            prediction=verified_selection(context,predict(context))
        # A final rejection remains empty (or keeps earlier verified choices).
        if prediction["status"]=="no_match": break
        hit=next((p for p in shortlist if p[0]["id"]==prediction["recipe_id"]),None)
        if hit is None: ai_provider.unavailable()
        chosen.append(hit[1]);pool.remove(hit)
    return {"recipes":chosen},MODEL
