"""Offline tests of the real integration and transport with an inference substitute."""
import datetime
import json
import os
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from backend import batch03_recipes as b
from backend.errors import APIError
from backend.batch03_core import expected,SYSTEM
from batch03_runtime.serve import server

TODAY=datetime.date(2026,12,17)
TOOLS=[{"id":1,"name":"炒鍋"},{"id":2,"name":"湯鍋"}]
def data(**kw):
    return dict(servings=2,count=3,difficulty="all",allow_missing=True,prioritize_expiring=True,
                cuisine_codes=["taiwanese"],method_codes=["stir_fry"],exclude_dislikes=True,**kw)
def foods(*names):
    return [{"id":i+1,"name":n,"expiry_date":TODAY} for i,n in enumerate(names)]

class PilotTests(unittest.TestCase):
    def test_default_and_local_guard(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertFalse(b.enabled())
            with self.assertRaises(APIError):
                b.assert_local_target(SimpleNamespace(host="127.0.0.1",port=5435,database="freshchef_batch17",username="freshchef_app"))
        with patch.dict(os.environ,{"AI_RECIPE_PROVIDER":"batch03","BATCH03_DEMO_ENABLED":"1"},clear=True):
            self.assertTrue(b.enabled())
            b.assert_local_target(SimpleNamespace(host="127.0.0.1",port=5435,database="freshchef_batch17",username="freshchef_app"))
            with self.assertRaises(APIError):
                b.assert_local_target(SimpleNamespace(host="neon.example",port=5432,database="freshchef_batch17",username="freshchef_app"))
    def test_model_selected_catalog_and_scaling(self):
        seen=[]
        def select(ctx):
            seen.append(ctx)
            return expected(ctx)
        result,model=b.recommend_candidates(data(),foods("高麗菜","蒜頭"),TOOLS,[],TODAY,predict=select)
        self.assertEqual(model,b.MODEL)
        self.assertEqual(len(result["recipes"]),3)
        self.assertEqual(result["recipes"][0]["title"],"蒜炒高麗菜")
        self.assertEqual(result["recipes"][0]["ingredients"][0]["quantity"],300)
        self.assertEqual(len({r["title"] for r in result["recipes"]}),3)
        self.assertTrue(all(r["cuisine_codes"]==["taiwanese"] for r in result["recipes"]))
        self.assertEqual(seen[0]["cuisine"],"台式")
        self.assertEqual(seen[0]["method"],"炒")
    def test_no_match_and_allergy_block_before_inference(self):
        def forbidden(_): self.fail("must not call model")
        for req,tools,restrictions in [
                ({**data(),"cuisine_codes":["french"]},TOOLS,[]),
                (data(),[],[]),
                (data(),TOOLS,[{"kind":"allergen","name":"蛋"}]),
                ({**data(),"allow_missing":False},TOOLS,[])]:
            self.assertEqual(b.recommend_candidates(req,[],tools,restrictions,TODAY,predict=forbidden)[0],{"recipes":[]})
    def test_invalid_prediction_rejected(self):
        with self.assertRaises(APIError):
            b.recommend_candidates(data(),[],TOOLS,[],TODAY,predict=lambda _:{"status":"ok","recipe_id":"invented"})
    def test_real_model_missing_salt_mismatch_uses_inventory_not_model(self):
        # Reproduce observed Windows Batch20: three candidates, five foods,
        # model selects R01 but erroneously reports missing salt.
        from backend.preferences import PreferenceProfile
        pantry=foods("番茄","雞蛋","食用油","鹽","白飯")
        for f in pantry[2:]:
            f["expiry_date"]=TODAY+datetime.timedelta(days=7)
        prediction=dict(status="ok",recipe_id="R01",missing_ingredients=["鹽"],
                        used_expiring=["番茄","雞蛋"],reason_code="expiry_priority")
        p=PreferenceProfile();p.add(5,"番茄炒蛋",["番茄","雞蛋"],["taiwanese"],["stir_fry"])
        for profile in (None,p):
            seen=[]
            def predict(ctx):
                seen.append(ctx)
                self.assertEqual([r["id"] for r in ctx["candidates"]],["R01","R02","R19"])
                self.assertEqual(b.check_output(ctx,prediction),(True,False,False))
                fixed=b.verified_selection(ctx,prediction)
                self.assertEqual(fixed,expected(ctx))
                return prediction
            req={**data(),"count":1}
            result,model=b.recommend_candidates(req,pantry,TOOLS,[],TODAY,predict=predict,preferences=profile)
            self.assertEqual(model,b.MODEL)
            self.assertEqual(len(seen),1)
            self.assertEqual(result["recipes"][0]["title"],"番茄炒蛋")
            valid=b.revalidate(result["recipes"][0],req,pantry,TOOLS,[])
            self.assertTrue(all(row["available"] for row in valid["ingredients"]))
            self.assertEqual(prediction["missing_ingredients"],["鹽"])

    def test_inventory_recomputed_for_real_missing_and_wrong_expiry(self):
        req={**data(),"count":1}
        pantry=foods("番茄","雞蛋","食用油")
        prediction=dict(status="ok",recipe_id="R01",missing_ingredients=[],
                        used_expiring=[],reason_code="best_match")
        result,_=b.recommend_candidates(req,pantry,TOOLS,[],TODAY,predict=lambda _:prediction)
        valid=b.revalidate(result["recipes"][0],req,pantry,TOOLS,[])
        self.assertEqual([i["name"] for i in valid["ingredients"] if not i["available"]],["鹽"])
        # Disallowing missing ingredients must still block before any call.
        def forbidden(_): self.fail("must not call model")
        self.assertEqual(b.recommend_candidates({**req,"allow_missing":False},pantry,TOOLS,[],TODAY,predict=forbidden)[0],{"recipes":[]})

    def test_selected_recipe_never_substituted_and_unsafe_still_rejected(self):
        entry=b.public(b.CATALOG[0])
        ctx=dict(inventory=entry["ingredients"],expiring=[],cuisine=entry["cuisine"],
                 method=entry["method"],difficulty=entry["difficulty"],equipment=entry["equipment"],
                 allergies=[],avoid=[],max_missing=0,candidates=[entry])
        base=expected(ctx)
        for bad in ({**base,"recipe_id":"R99"}, {**base,"missing_ingredients":"鹽"},
                    {**base,"used_expiring":["番茄","番茄"]},
                    {**base,"reason_code":"constraints_not_met"},
                    {**base,"status":"no_match"}):
            with self.assertRaises(APIError):
                b.verified_selection(ctx,bad)
        for restricted in ({**ctx,"allergies":["蛋"]},{**ctx,"avoid":["番茄"]},
                           {**ctx,"equipment":[]},{**ctx,"method":"煮"},
                           {**ctx,"inventory":[],"max_missing":0}):
            with self.assertRaises(APIError):
                b.verified_selection(restricted,base)
        # If the model chooses another eligible candidate, keep that ID.
        second=b.public(b.CATALOG[1])
        two={**ctx,"candidates":[entry,second],"inventory":entry["ingredients"]+second["ingredients"]}
        chosen={**base,"recipe_id":"R02","missing_ingredients":["鹽"]}
        self.assertEqual(b.verified_selection(two,chosen)["recipe_id"],"R02")

    def test_false_reject_does_not_fake_success(self):
        no=dict(status="no_match",recipe_id=None,missing_ingredients=[],used_expiring=[],reason_code="constraints_not_met")
        self.assertEqual(b.recommend_candidates(data(),[],TOOLS,[],TODAY,predict=lambda _:no)[0],{"recipes":[]})
    def test_hotfix2_full_synthetic_pantry_with_preferences_on_off(self):
        from backend.preferences import PreferenceProfile
        pantry=foods(*sorted({n for e in b.CATALOG for n,_,_ in e["ingredients"]}))
        self.assertEqual(len(pantry),27)
        tools=TOOLS+[{"id":3,"name":"烤箱"},{"id":4,"name":"電鍋"}]
        req={**data(),"count":1,"servings":1,"allow_missing":False,
             "prioritize_expiring":False,"cuisine_codes":[],"method_codes":[]}
        ratings={"R01":4,"R02":4,"R05":5,"R06":5,"R07":3,"R10":2,"R12":2,"R14":1,"R19":3,"R20":5}
        profile=PreferenceProfile()
        for e in b.CATALOG:
            profile.add(ratings[e["id"]],e["title"],[n for n,_,_ in e["ingredients"]],
                        [e["cuisine"]],[e["method"]])
        no=dict(status="no_match",recipe_id=None,missing_ingredients=[],used_expiring=[],reason_code="constraints_not_met")
        for preferences,expected_ids,title in (
                (None,[["R01","R02","R05","R06"],["R01"]],"番茄炒蛋"),
                (profile,[["R05"]],"鹽烤鮭魚")):
            seen=[]
            def predict(ctx):
                seen.append([r["id"] for r in ctx["candidates"]])
                self.assertEqual(ctx["inventory"],sorted({n for r in ctx["candidates"] for n in r["ingredients"]}))
                self.assertEqual(len(ctx["inventory"]),12 if len(ctx["candidates"])==4 else (4 if preferences is None else 3))
                self.assertEqual(ctx["expiring"],[])
                self.assertEqual(ctx["max_missing"],0)
                return no if len(ctx["candidates"])>1 else expected(ctx)
            result,model=b.recommend_candidates(req,pantry,tools,[],TODAY,predict=predict,preferences=preferences)
            self.assertEqual(seen,expected_ids)
            self.assertEqual(model,b.MODEL)
            self.assertEqual([r["title"] for r in result["recipes"]],[title])
            self.assertIsNotNone(b.revalidate(result["recipes"][0],req,pantry,tools,[]))

    def test_hotfix2_retry_preserves_missing_expiry_and_limits(self):
        no=dict(status="no_match",recipe_id=None,missing_ingredients=[],used_expiring=[],reason_code="constraints_not_met")
        pantry=foods("雞蛋","番茄","高麗菜","蒜頭","白飯","杏鮑菇","胡椒")
        seen=[]
        def predict(ctx):
            seen.append(ctx)
            if len(seen)==2:
                self.assertEqual([r["id"] for r in ctx["candidates"]],["R01"])
                self.assertEqual(ctx["inventory"],sorted(["番茄","雞蛋"]))
                self.assertEqual(ctx["expiring"],ctx["inventory"])
                self.assertEqual(ctx["max_missing"],2)
                self.assertEqual(expected(ctx)["missing_ingredients"],sorted(["食用油","鹽"]))
                return expected(ctx)
            return no
        result,_=b.recommend_candidates(data(),pantry,TOOLS,[],TODAY,predict=predict)
        self.assertEqual([r["title"] for r in result["recipes"]],["番茄炒蛋"])
        # Three invocations: initial decline, single successful retry, later decline.
        self.assertEqual(len(seen),3)
        self.assertEqual(len(seen[2]["candidates"]),2)

    def test_hotfix2_final_decline_and_failure_are_not_fake_recommendations(self):
        no=dict(status="no_match",recipe_id=None,missing_ingredients=[],used_expiring=[],reason_code="constraints_not_met")
        pantry=foods("番茄","雞蛋","食用油","鹽","高麗菜","蒜頭")
        for req,expected_calls in (({**data(),"count":1},2),
                                  ({**data(),"count":1,"allow_missing":False},2)):
            seen=[]
            def decline(ctx):
                seen.append(ctx)
                return no
            self.assertEqual(b.recommend_candidates(req,pantry,TOOLS,[],TODAY,predict=decline)[0],{"recipes":[]})
            self.assertEqual(len(seen),expected_calls)
        seen=[]
        def singleton_decline(ctx):
            seen.append(ctx)
            return no
        self.assertEqual(b.recommend_candidates({**data(),"count":1,"allow_missing":False},
                 foods("番茄","雞蛋","食用油","鹽"),TOOLS,[],TODAY,predict=singleton_decline)[0],{"recipes":[]})
        self.assertEqual(len(seen),1)
        for fail in ("transport","malformed","contradictory"):
            seen=[]
            def broken(ctx):
                seen.append(ctx)
                if fail=="transport": b.ai_provider.unavailable()
                if fail=="malformed": return {"status":"no_match"}
                return {**no,"recipe_id":"R01"}
            with self.assertRaises(APIError):
                b.recommend_candidates(data(),pantry,TOOLS,[],TODAY,predict=broken)
            self.assertEqual(len(seen),1)

    def test_avoid_revalidated_after_model(self):
        raw=b.recommend_candidates(data(),foods("雞蛋","番茄"),TOOLS,[],TODAY,predict=expected)[0]["recipes"][0]
        self.assertEqual(raw["title"],"番茄炒蛋")
        self.assertIsNone(b.revalidate(raw,data(),foods("雞蛋","番茄"),TOOLS,[{"kind":"allergen","name":"蛋"}]))
        self.assertIsNone(b.revalidate(raw,data(),foods("雞蛋","番茄"),TOOLS,[{"kind":"avoid","name":"雞蛋"}]))
        self.assertIsNone(b.revalidate({**raw,"title":"fake"},data(),[],TOOLS,[]))
    def test_multi_selection_and_no_missing(self):
        req={**data(),"cuisine_codes":["thai","japanese"],"method_codes":["boil","stir_fry"],"allow_missing":False}
        rs=b.recommend_candidates(req,foods("豆腐","味噌","海帶芽","水"),TOOLS,[],TODAY,predict=expected)[0]["recipes"]
        self.assertEqual([r["title"] for r in rs],["味噌豆腐湯"])
    def test_local_http_protocol_with_model_double(self):
        token="a"*64
        def predictor(messages):
            self.assertEqual(messages[0]["content"],SYSTEM)
            return json.dumps(expected(json.loads(messages[1]["content"])),ensure_ascii=False),"stop"
        httpd=server(token,predictor,port=0)
        thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
        try:
            with patch.object(b,"ENDPOINT",f"http://127.0.0.1:{httpd.server_port}/v1/chat/completions"), patch.dict(os.environ,{"BATCH03_API_TOKEN":token}):
                self.assertEqual(len(b.recommend_candidates({**data(),"count":1},[],TOOLS,[],TODAY)[0]["recipes"]),1)
            with patch.object(b,"ENDPOINT",f"http://127.0.0.1:{httpd.server_port}/v1/chat/completions"), patch.dict(os.environ,{"BATCH03_API_TOKEN":"b"*64}):
                with self.assertRaises(APIError):b.recommend_candidates({**data(),"count":1},[],TOOLS,[],TODAY)
        finally:
            httpd.shutdown();httpd.server_close();thread.join(timeout=3)

if __name__=="__main__":unittest.main()
