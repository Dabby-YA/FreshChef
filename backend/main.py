"""FastAPI 入口；全部 60 支原契約 API 已有實作，原 YAML 保留。"""
from pathlib import Path
from starlette.middleware.cors import CORSMiddleware
from .cloud import pages_origin
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException
import yaml
from .auth import router as auth_router, Limiter
from .avatar import router as avatar_router
from .ingredients import router as ingredients_router
from .masters import router as masters_router
from .family import router as family_router
from .notifications import router as notifications_router
from .recognition import router as recognition_router
from .recipes import router as recipes_router
from .shopping import router as shopping_router
from .prices import router as prices_router
from .nutrition import router as nutrition_router
from .meal_plans import router as meal_plan_router
from .security import APIError
from .http_safety import ResponseSafetyMiddleware, security_headers
from .observability import Monitor, ObservabilityMiddleware
from .ops import router as ops_router, DatabaseProbe

ROOT=Path(__file__).resolve().parents[1]
CONTRACT=ROOT/"docs"/"FreshChef_API_V1.3.5.yaml"
BATCH17_CONTRACT=ROOT/"docs"/"FreshChef_API_V1.3.6.yaml"
BATCH19_CONTRACT=ROOT/"docs"/"FreshChef_API_V1.3.6_Batch19.yaml"
BATCH20_CONTRACT=ROOT/"docs"/"FreshChef_API_V1.3.6_Batch20.yaml"
BATCH21_CONTRACT=ROOT/"docs"/"FreshChef_API_V1.3.6_Batch21.yaml"
CURRENT_CONTRACT=ROOT/"docs"/"FreshChef_API_V1.3.6_Batch22.yaml"

def failure(status,code,message):
    return JSONResponse({"success":False,"error":{"code":code,"message":message}},status_code=status)

def create_app():
    app=FastAPI(title="FreshChef AI｜Modern V1.3.6 Batch 22",version="1.3.6",
                description="61 項 API；影像辨識候選修正，保留原操作與資料庫版本。")
    app.add_middleware(ResponseSafetyMiddleware)
    app.state.monitor=Monitor()
    app.state.database_probe=DatabaseProbe()
    # 後加入的 middleware 位於外層，包含 request size 拒絕及所有 API 例外。
    app.add_middleware(ObservabilityMiddleware, monitor=app.state.monitor)
    app.state.limiter=Limiter()
    app.include_router(ops_router)
    app.include_router(auth_router)
    app.include_router(avatar_router)
    app.include_router(recognition_router)
    app.include_router(ingredients_router)
    app.include_router(masters_router)
    app.include_router(family_router)
    app.include_router(notifications_router)
    app.include_router(recipes_router)
    app.include_router(shopping_router)
    app.include_router(prices_router)
    app.include_router(nutrition_router)
    app.include_router(meal_plan_router)

    @app.exception_handler(APIError)
    async def api_error(request,exc):
        return failure(exc.status,exc.code,exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation(request,exc):
        # 與原 API 契約一致，400 而非 FastAPI 預設 422；不回傳原始密碼。
        return failure(400,"VALIDATION_ERROR","輸入資料錯誤")

    @app.exception_handler(HTTPException)
    async def http_error(request,exc):
        return failure(exc.status_code,{404:"NOT_FOUND",405:"METHOD_NOT_ALLOWED",413:"FILE_TOO_LARGE"}.get(exc.status_code,"HTTP_ERROR"),"請求無法處理")

    @app.exception_handler(Exception)
    async def unexpected(request,exc):
        response = failure(500,"INTERNAL_ERROR","伺服器錯誤")
        response.headers.update(security_headers(request.url.path))
        request_id = getattr(request.state,"request_id",None)
        if request_id:
            response.headers["X-Request-ID"] = request_id
        return response

    @app.get("/openapi.yaml",include_in_schema=False)
    def original_contract():
        return FileResponse(CONTRACT,media_type="application/yaml")

    @app.get("/openapi-v1.3.6.yaml",include_in_schema=False)
    def batch17_contract():
        return FileResponse(BATCH17_CONTRACT,media_type="application/yaml")

    @app.get("/openapi-batch19.yaml",include_in_schema=False)
    def batch19_contract():
        return FileResponse(BATCH19_CONTRACT,media_type="application/yaml")

    @app.get("/openapi-batch20.yaml",include_in_schema=False)
    def batch20_contract():
        return FileResponse(BATCH20_CONTRACT,media_type="application/yaml")

    @app.get("/openapi-batch21.yaml",include_in_schema=False)
    def batch21_contract():
        return FileResponse(BATCH21_CONTRACT,media_type="application/yaml")

    @app.get("/openapi-batch22.yaml",include_in_schema=False)
    def current_contract():
        return FileResponse(CURRENT_CONTRACT,media_type="application/yaml")

    # Swagger 使用新版 YAML 的已註冊子集，避免未遷移端點被誤認為能執行。
    generated_openapi=app.openapi
    def openapi():
        if app.openapi_schema:
            return app.openapi_schema
        spec=yaml.safe_load(CURRENT_CONTRACT.read_text(encoding="utf-8"))
        # FastAPI 版本可能使用巢狀 IncludedRouter；直接以原生成器的 paths 為準。
        implemented={(path.removeprefix("/api/v1"),method)
                     for path,methods in generated_openapi()["paths"].items()
                     if path.startswith("/api/v1/") for method in methods}
        spec["paths"]={p:{m:op for m,op in methods.items() if (p,m) in implemented}
                       for p,methods in spec["paths"].items() if any((p,m) in implemented for m in methods)}
        spec["info"]["description"]="Modern V1.3.6 Batch 22：保留 61 項操作；影像辨識候選由人工修正核對。本版 YAML：/openapi-batch22.yaml，歷史 YAML 保留。"
        spec["servers"]=[{"url":"/api/v1"}]
        app.openapi_schema=spec
        return spec
    app.openapi=openapi
    return app

app=create_app()
if origin := pages_origin():
    app.add_middleware(CORSMiddleware, allow_origins=[origin], allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"], expose_headers=["X-Request-ID"])
