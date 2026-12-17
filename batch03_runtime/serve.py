"""Loopback-only OpenAI-compatible inference for the verified Batch03 LoRA adapter."""
import argparse
import hashlib
import hmac
import json
import os
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from backend.batch03_core import SYSTEM

ROOT=Path(__file__).resolve().parents[1]
BASE="Qwen/Qwen2.5-1.5B-Instruct"
MODEL="freshchef-llm-batch03"

def verify_adapter(path):
    path=Path(path)
    expected=json.loads((Path(__file__).parent/"adapter_sha256.json").read_text(encoding="utf-8"))
    for name,sha in expected.items():
        p=path/name
        if not p.is_file() or p.is_symlink(): raise ValueError("missing adapter file: "+name)
        with p.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=sha: raise ValueError("adapter checksum mismatch: "+name)
    cfg=json.loads((path/"adapter_config.json").read_text(encoding="utf-8"))
    if cfg["base_model_name_or_path"]!=BASE or cfg["peft_type"]!="LORA": raise ValueError("unexpected adapter config")
    return path

def load_predictor(path,device):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from peft import PeftModel
    if device=="cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA not available; use --device cpu")
    tokenizer=AutoTokenizer.from_pretrained(str(path),trust_remote_code=False,local_files_only=True)
    if tokenizer.pad_token_id is None: tokenizer.pad_token=tokenizer.eos_token
    # Full precision CPU or float16 CUDA; not the training NF4 runtime.
    dtype=torch.float16 if device=="cuda" else torch.float32
    base=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=dtype,
              trust_remote_code=False,use_safetensors=True).to(device)
    model=PeftModel.from_pretrained(base,str(path),is_trainable=False).eval()
    def predict(messages):
        prompt=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,
                  return_dict=False,return_tensors="pt").to(device)
        if prompt.shape[-1]>1316: raise ValueError("context exceeds pilot token budget")
        with torch.inference_mode():
            out=model.generate(input_ids=prompt,attention_mask=torch.ones_like(prompt),
                max_new_tokens=220,do_sample=False,pad_token_id=tokenizer.pad_token_id,
                eos_token_id=tokenizer.eos_token_id,use_cache=True)
        tokens=out[0,prompt.shape[-1]:]
        return tokenizer.decode(tokens,skip_special_tokens=True).strip(), ("length" if len(tokens)>=220 and tokens[-1].item()!=tokenizer.eos_token_id else "stop")
    return predict

def server(token,predict,port=8010):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass  # No request content, key or caller information.
        def reply(self,status,data):
            raw=json.dumps(data,ensure_ascii=False).encode("utf-8")
            self.send_response(status);self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(raw)));self.end_headers();self.wfile.write(raw)
        def authed(self):
            return hmac.compare_digest(self.headers.get("Authorization","").encode("utf-8"),("Bearer "+token).encode("ascii"))
        def do_GET(self):
            if self.path!="/health": self.reply(404,{"error":"not found"});return
            self.reply(200,{"status":"ok","model":MODEL})
        def do_POST(self):
            if self.path!="/v1/chat/completions": self.reply(404,{"error":"not found"});return
            if not self.authed(): self.reply(401,{"error":"unauthorized"});return
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 1<=length<=65536: raise ValueError()
                body=json.loads(self.rfile.read(length))
                msgs=body["messages"]
                if body["model"]!=MODEL or body["max_tokens"]!=220 or len(msgs)!=2 or msgs[0]!={"role":"system","content":SYSTEM} or msgs[1]["role"]!="user" or not isinstance(msgs[1]["content"],str):
                    raise ValueError()
                ctx=json.loads(msgs[1]["content"])
                if set(ctx)!={"inventory","expiring","cuisine","method","difficulty","equipment","allergies","avoid","max_missing","candidates"}: raise ValueError()
            except (ValueError,TypeError,KeyError,IndexError,AttributeError):
                self.reply(400,{"error":"invalid ranking request"});return
            try:
                content,finish=predict(msgs)
            except Exception:
                self.reply(503,{"error":"inference unavailable"});return
            self.reply(200,{"model":MODEL,"choices":[{"finish_reason":finish,"message":{"role":"assistant","content":content}}]})
    return HTTPServer(("127.0.0.1",port),Handler)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--adapter",type=Path,required=True)
    ap.add_argument("--device",choices=["cpu","cuda"],default="cpu")
    ap.add_argument("--verify-only",action="store_true")
    args=ap.parse_args()
    path=verify_adapter(args.adapter)
    print("PASS: Batch03 adapter and tokenizer SHA256",flush=True)
    if args.verify_only:return
    from dotenv import dotenv_values
    token=os.getenv("BATCH03_API_TOKEN") or dotenv_values(ROOT/".env").get("BATCH03_API_TOKEN","")
    if not re.fullmatch(r"[a-f0-9]{64}",token or ""): raise SystemExit("Set a 64 hex BATCH03_API_TOKEN in .env")
    print("Loading base Qwen + Batch03 LoRA; initial download may take time",flush=True)
    predictor=load_predictor(path,args.device)
    with server(token,predictor) as httpd:
        print("FreshChef LLM Batch03 ready: http://127.0.0.1:8010/health",flush=True)
        try: httpd.serve_forever()
        except KeyboardInterrupt: pass

if __name__=="__main__": main()
