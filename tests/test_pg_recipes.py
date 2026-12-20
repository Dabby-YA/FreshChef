"""隔離 PostgreSQL + FastAPI 真實資料流；AI provider 由測試替身取代（不外送、不收費）。"""
import copy,io,os,secrets,uuid
from datetime import timedelta
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy import text
from backend.main import create_app
from backend.db import database_url,transaction
from backend.inventory_rules import today_tw

pytestmark=pytest.mark.skipif(os.getenv("FRESHCHEF_PG_TEST")!="1",reason="須明確啟用獨立 PostgreSQL 驗收")

def test_recipe_workflow(monkeypatch):
    url=database_url()
    assert (url.host,url.port,url.database,url.username)==("127.0.0.1",5434,"freshchef_test","freshchef_test")
    monkeypatch.setenv("JWT_SECRET_KEY",secrets.token_hex(32));monkeypatch.setenv("AI_ENABLED","0")
    tag=secrets.token_hex(8);pw=secrets.token_urlsafe(18)
    emails=[f"recipe-{i}-{tag}@example.invalid" for i in range(2)]
    client=TestClient(create_app());today=today_tw()
    monkeypatch.setattr("backend.recipes.today_tw",lambda:today)
    def call(method,path,status=200,data=None,token=None,files=None):
        r=client.request(method,"/api/v1"+path,json=data,files=files,headers={"Authorization":"Bearer "+token} if token else {})
        assert r.status_code==status,(method,path,r.status_code,r.text)
        assert r.json()["success"]==(status<400)
        return r.json().get("data")
    try:
        tokens=[]
        for email in emails:
            call("POST","/auth/register",201,{"email":email,"password":pw,"display_name":"驗收"})
            tokens.append(call("POST","/auth/login",data={"email":email,"password":pw})["access_token"])
        u,v=tokens
        def ingredient(name,owner=u,days=2):
            data={"name":name,"storage":"refrigerated"}
            if days is not None: data.update(expiry_date=(today+timedelta(days=days)).isoformat(),expiry_source="label")
            return call("POST","/ingredients",201,data,owner)["id"]
        egg=ingredient("雞蛋");tomato=ingredient("番茄",days=5);expired=ingredient("番茄",days=-1)
        unknown=ingredient("雞蛋",days=None);other=ingredient("雞蛋",v)
        member=call("POST","/family/members",201,{"name":"TEST_PRIVATE_NAME","allergens":["牛奶"],"notes":"TEST_PRIVATE_NOTE"},u)
        tools=call("GET","/kitchenware",token=u);assert tools
        tool=tools[0]["id"];call("PUT",f"/kitchenware/{tool}/ownership",data={"owned":True},token=u)
        data={"servings":2,"ingredient_ids":[egg,tomato],"kitchenware_ids":[tool],"member_ids":[member["id"]],"difficulty":"easy"}
        call("POST","/recipes/recommendations",503,data,u)
        call("POST","/recipes/recommendations",400,{**data,"ingredient_ids":[other]},u)
        call("POST","/recipes/recommendations",400,{**data,"ingredient_ids":[expired]},u)
        call("POST","/recipes/recommendations",400,{**data,"ingredient_ids":[unknown]},u)
        png=io.BytesIO();Image.new("RGB",(10,10)).save(png,"PNG");raw=png.getvalue()
        call("POST","/ingredients/recognize",503,token=u,files={"file":("test.png",raw,"image/png")})
        call("POST","/ingredients/recognize",415,token=u,files={"file":("fake.jpg",b"not image","image/jpeg")})
        base={"title":"番茄炒蛋","difficulty":"easy","minutes":10,"ingredients":[{"name":"雞蛋","quantity":2,"unit":"顆"},{"name":"番茄","quantity":1,"unit":"顆"}],"steps":["加熱並煮熟"],"kitchenware_ids":[tool],"warnings":[]}
        bad=copy.deepcopy(base);bad["ingredients"].append({"name":"奶油","quantity":1,"unit":"匙"})
        wrong_tool=copy.deepcopy(base);wrong_tool["kitchenware_ids"]=[2**62]
        wrong_difficulty=copy.deepcopy(base);wrong_difficulty["difficulty"]="hard"
        seen=[]
        def mock_generate(system,context,image=None):
            seen.append(context)
            if image is not None:
                assert image[0]=="image/jpeg"
                return {"items":[{"name":"雞蛋","alternatives":["鴨蛋"],"expiry_date":"2026-12-30"},{"name":"高麗菜"}]},"test-double"
            assert "TEST_PRIVATE_NAME" not in str(context) and "TEST_PRIVATE_NOTE" not in str(context)
            assert "member_ids" not in context and "ingredient_ids" not in context
            return {"recipes":[bad,wrong_tool,wrong_difficulty,base]},"test-double"
        monkeypatch.setattr("backend.ai_provider.generate",mock_generate)
        before=call("GET","/ingredients",token=u)
        recognized=call("POST","/ingredients/recognize?mode=receipt",token=u,files={"file":("test.png",raw,"image/png")})["items"]
        assert recognized[0]=={"name":"雞蛋","confidence":None,"alternatives":["鴨蛋"],"expiry_date":None}
        assert recognized[1]["name"]=="高麗菜" and recognized[1]["confidence"] is None
        recipes=call("POST","/recipes/recommendations",data=data,token=u)
        assert len(recipes)==1 and recipes[0]["title"]=="番茄炒蛋"
        rid=recipes[0]["id"];assert call("GET",f"/recipes/{rid}",token=u)==recipes[0]
        assert recipes[0]["cuisine_codes"]==recipes[0]["method_codes"]==[]
        # Batch 17：舊客戶端仍可用；真正的 PG 多對多持久化、反向查詢及越權測試。
        tagged={**base,"cuisine_codes":["japanese"],"method_codes":["stir_fry"]}
        filter_data={**data,"cuisine_codes":["japanese","thai"],"method_codes":["stir_fry"]}
        def tagged_generate(system,context,image=None):
            assert context["cuisine_codes"]==["japanese","thai"]
            assert context["method_codes"]==["stir_fry"]
            assert context["cuisine_catalog"]["japanese"]=="日式"
            assert context["method_catalog"]["stir_fry"]=="炒"
            return {"recipes":[base,{**tagged,"cuisine_codes":["italian"]},tagged]},"test-double"
        monkeypatch.setattr("backend.ai_provider.generate",tagged_generate)
        filtered=call("POST","/recipes/recommendations",data=filter_data,token=u)
        assert len(filtered)==1
        tid=filtered[0]["id"]
        assert filtered[0]["cuisine_codes"]==["japanese"] and filtered[0]["method_codes"]==["stir_fry"]
        assert call("GET",f"/recipes/{tid}",token=u)==filtered[0]
        call("GET",f"/recipes/{tid}",404,token=v)
        call("POST","/recipes/recommendations",400,{**data,"cuisine_codes":["invalid"]},u)
        with transaction() as s:
            assert s.scalar(text("SELECT count(*) FROM cuisine_styles"))==12
            assert s.scalar(text("SELECT count(*) FROM cooking_methods"))==12
            assert s.scalar(text("SELECT cuisine_code FROM recipe_cuisines WHERE recipe_id=:id"),{"id":tid})=="japanese"
            assert s.scalar(text("SELECT method_code FROM recipe_methods WHERE recipe_id=:id"),{"id":tid})=="stir_fry"
            assert s.scalar(text("SELECT request_json->'cuisine_codes' FROM recipe_recommendations WHERE id=(SELECT recommendation_id FROM recipes WHERE id=:id)"),{"id":tid})==["japanese","thai"]
        monkeypatch.setattr("backend.ai_provider.generate",mock_generate)
        assert call("GET","/ingredients",token=u)==before
        call("GET",f"/recipes/{rid}",404,token=v)
        assert call("GET","/recipes/history",token=u)==[]
        assert call("GET","/recipes/history",token=v)==[]
        assert call("POST","/recipes/recommendations",data={**data,"difficulty":"medium"},token=u)==[]
        # 完成時重新檢查全家庭過敏及所有食材，失敗不可部分更新。
        add=call("POST","/family/members",201,{"name":"驗收過敏","allergens":["蛋"]},u)
        payload={"request_id":str(uuid.uuid4()),"consumptions":[{"ingredient_id":egg,"stock_status":"depleted"},{"ingredient_id":tomato,"stock_status":"remaining"}]}
        call("POST",f"/recipes/{rid}/complete",400,payload,u)
        call("DELETE",f"/family/members/{add['id']}",token=u)
        call("POST",f"/recipes/{rid}/complete",404,payload,v)
        call("POST",f"/recipes/{rid}/complete",404,{**payload,"consumptions":[*payload["consumptions"],{"ingredient_id":other,"stock_status":"depleted"}]},u)
        call("POST",f"/recipes/{rid}/complete",400,{**payload,"consumptions":[*payload["consumptions"],{"ingredient_id":expired,"stock_status":"depleted"}]},u)
        assert call("GET","/ingredients",token=u)==before
        result=call("POST",f"/recipes/{rid}/complete",data=payload,token=u)
        assert {r["id"]:r["stock_status"] for r in result["updated_ingredients"]}=={egg:"depleted",tomato:"remaining"}
        assert call("POST",f"/recipes/{rid}/complete",data={**payload,"consumptions":list(reversed(payload["consumptions"]))},token=u)==result
        call("POST",f"/recipes/{rid}/complete",409,{**payload,"consumptions":[{"ingredient_id":egg,"stock_status":"remaining"}]},u)
        rows=call("GET","/recipes/history",token=u)
        assert len(rows)==1 and rows[0]["rating"] is None and rows[0]["cooking_id"]==result["cooking_id"]
        assert {k:rows[0][k] for k in recipes[0]}==recipes[0]
        assert rows[0]["cooked_at"]
        cid=result["cooking_id"]; path=f"/recipes/history/{cid}/rating"
        call("PUT",path,404,{"rating":5},v)
        for bad in ({"rating":0},{"rating":6},{"rating":True},{"rating":"5"},{"rating":3.5},{},{"rating":4,"user_id":99}):
            call("PUT",path,400,bad,u)
        baseline=call("GET","/ingredients",token=u)
        assert call("PUT",path,data={"rating":5},token=u)=={"cooking_id":cid,"rating":5}
        assert call("PUT",path,data={"rating":5},token=u)=={"cooking_id":cid,"rating":5}
        assert call("GET","/recipes/history",token=u)[0]["rating"]==5
        assert call("PUT",path,data={"rating":3},token=u)["rating"]==3
        assert call("PUT",path,data={"rating":None},token=u)["rating"] is None
        assert call("GET","/ingredients",token=u)==baseline
        # 同一道食譜再次完成、評價互相獨立；原 UUID 不會重扣或重寫評價。
        rated={ "request_id":str(uuid.uuid4()),"consumptions":[{"ingredient_id":tomato,"stock_status":"remaining"}],"rating":4}
        second=call("POST",f"/recipes/{rid}/complete",data=rated,token=u)
        cid2=second["cooking_id"]
        assert cid2!=cid
        assert [r["rating"] for r in call("GET","/recipes/history",token=u)]==[4,None]
        assert call("PUT",f"/recipes/history/{cid2}/rating",data={"rating":2},token=u)["rating"]==2
        assert call("POST",f"/recipes/{rid}/complete",data=rated,token=u)==second
        call("POST",f"/recipes/{rid}/complete",409,{**rated,"rating":5},u)
        assert [r["rating"] for r in call("GET","/recipes/history",token=u)]==[2,None]
        assert call("GET","/recipes/history",token=v)==[]
        # Batch20: same eligible candidates, same provider order; live ratings decide rank.
        alternative={**base,"title":"清炒高麗菜","ingredients":[{"name":"高麗菜","quantity":150,"unit":"克"}]}
        def preference_generate(system,context):
            assert "use_preferences" not in context and "rating" not in context and "history" not in context
            return {"recipes":[alternative,base]},"provider-double"
        monkeypatch.setattr("backend.ai_provider.generate",preference_generate)
        req={**data,"ingredient_ids":[tomato],"count":1}
        path2=f"/recipes/history/{cid2}/rating"
        assert call("POST","/recipes/recommendations",data=req,token=u)[0]["title"]=="清炒高麗菜"
        call("PUT",path2,data={"rating":5},token=u)
        assert call("POST","/recipes/recommendations",data=req,token=u)[0]["title"]=="番茄炒蛋"
        assert call("POST","/recipes/recommendations",data={**req,"use_preferences":False},token=u)[0]["title"]=="清炒高麗菜"
        call("POST","/recipes/recommendations",400,{**req,"use_preferences":"false"},u)
        call("PUT",f"/kitchenware/{tool}/ownership",data={"owned":True},token=v)
        # Member v owns an egg expiring in two days. Expiry remains a hard
        # ranking priority even without a preference profile. Compare both
        # preference settings with the other ranking input held constant.
        assert call("POST","/recipes/recommendations",data={"servings":2,"count":1,"prioritize_expiring":True},token=v)[0]["title"]=="番茄炒蛋"
        neutral_req={"servings":2,"count":1,"prioritize_expiring":False}
        for use_preferences in (False,True):
            assert call("POST","/recipes/recommendations",data={**neutral_req,"use_preferences":use_preferences},token=v)[0]["title"]=="清炒高麗菜"
        assert call("GET","/recipes/history",token=v)==[]
        call("PUT",path2,data={"rating":None},token=u)
        assert call("POST","/recipes/recommendations",data=req,token=u)[0]["title"]=="清炒高麗菜"
        call("PUT",path2,data={"rating":2},token=u)
        # Remove the synthetic restriction, whose conservative oil/butter alias blocks all seven.
        call("DELETE",f"/family/members/{member['id']}",token=u)
        # Weekly API uses the same stored score, without rewriting earlier plans.
        for t in tools:
            if t["name"] in ("炒鍋","電鍋"):
                call("PUT",f"/kitchenware/{t['id']}/ownership",data={"owned":True},token=u)
        plan_req={"budget":1500,"people":2}
        old_plan=call("POST","/meal-plans",201,{**plan_req,"use_preferences":False},u)
        personalized=call("POST","/meal-plans",201,plan_req,u)
        assert old_plan["days"][0]["title"]=="番茄雞蛋豆腐飯"
        assert personalized["days"][0]["title"]!="番茄雞蛋豆腐飯"
        assert len({d["title"] for d in personalized["days"]})==7
        assert personalized["estimated_total"]<=1500
        assert call("GET",f"/meal-plans/{old_plan['id']}",token=u)==old_plan
        assert call("GET","/ingredients",token=u)==baseline
        with transaction() as s:
            assert s.scalar(text("SELECT rating FROM cooking_history WHERE id=:i"),{"i":cid2})==2
            assert s.scalar(text("SELECT rating FROM cooking_history WHERE id=:i"),{"i":cid}) is None
            assert s.scalar(text("SELECT count(*) FROM ingredient_usage_logs WHERE cooking_id=:i"),{"i":cid2})==1
        from sqlalchemy.exc import IntegrityError
        with pytest.raises(IntegrityError):
            with transaction() as s:
                s.execute(text("UPDATE cooking_history SET rating=6 WHERE id=:i"),{"i":cid2})
        with transaction() as s:
            assert s.scalar(text("SELECT count(*) FROM ingredient_usage_logs WHERE cooking_id=:i"),{"i":result["cooking_id"]})==2
            assert s.scalar(text("SELECT count(*) FROM ocr_records WHERE user_id=(SELECT id FROM users WHERE email=:e)"),{"e":emails[0]})==1
    finally:
        with transaction() as s:
            for email in emails:
                uid=s.scalar(text("SELECT id FROM users WHERE email=:e"),{"e":email})
                if uid is None: continue
                for stmt in (
                    "DELETE FROM weekly_meal_plans WHERE user_id=:uid",
                    "DELETE FROM ingredient_usage_logs WHERE user_id=:uid",
                    "DELETE FROM cooking_history WHERE user_id=:uid",
                    "DELETE FROM recipe_kitchenware WHERE recipe_id IN (SELECT id FROM recipes WHERE user_id=:uid)",
                    "DELETE FROM recipe_steps WHERE recipe_id IN (SELECT id FROM recipes WHERE user_id=:uid)",
                    "DELETE FROM recipe_ingredients WHERE user_id=:uid",
                    "DELETE FROM recipes WHERE user_id=:uid",
                    "DELETE FROM recipe_recommendations WHERE user_id=:uid",
                    "DELETE FROM ocr_records WHERE user_id=:uid",
                    "DELETE FROM notifications WHERE user_id=:uid",
                    "DELETE FROM ingredient_categories WHERE ingredient_id IN (SELECT id FROM ingredients WHERE user_id=:uid)",
                    "DELETE FROM ingredients WHERE user_id=:uid",
                    "DELETE FROM user_kitchenware WHERE user_id=:uid",
                    "DELETE FROM member_food_restrictions WHERE member_id IN (SELECT id FROM family_members WHERE user_id=:uid)",
                    "DELETE FROM family_members WHERE user_id=:uid",
                    "DELETE FROM user_sessions WHERE user_id=:uid",
                    "DELETE FROM password_resets WHERE user_id=:uid",
                    "DELETE FROM family_settings WHERE user_id=:uid",
                    "DELETE FROM users WHERE id=:uid"):
                    s.execute(text(stmt),{"uid":uid})
