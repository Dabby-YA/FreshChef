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
    def test_false_reject_does_not_fake_success(self):
        no=dict(status="no_match",recipe_id=None,missing_ingredients=[],used_expiring=[],reason_code="constraints_not_met")
        self.assertEqual(b.recommend_candidates(data(),[],TOOLS,[],TODAY,predict=lambda _:no)[0],{"recipes":[]})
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
