"""Приватний запуск S4 з кореня репозиторію: python -m uvicorn agents.app:app."""

import os
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import TypeAdapter, ValidationError

from .coach import provider, suggest_question
from .dialogue import Dialogue, Submission, respond
from .evaluation import InvalidPlan, validate_plan
from .gateway import ROOT, StdioTools, ToolError, server_parameters
from .manual import check_versions, manual_plan, preview, require_plans_visible, verify_draft
from .models import (
    MCP_RULES_VERSION,
    SCENARIO_WINDOWS,
    CatalogItem,
    CreateRun,
    Draft,
    ManualInput,
    Preview,
    Role,
    Run,
    RunView,
    SaveDraft,
    Scenario,
    Versions,
)
from .planner import EmptyPlan, make_plan

if TYPE_CHECKING:
    from .shared import SharedAccess

ERRORS = {
    401: {"unauthenticated"},
    403: {"forbidden"},
    404: {"not_found"},
    409: {
        "stale_revision", "stale_draft", "manual_fixed", "manual_required",
        "finished", "duplicate_turn", "chat_open",
    },
    422: {
        "invalid_input",
        "unknown_plan",
        "empty_plan",
        "unknown_id",
        "duplicate_task",
        "ineligible",
        "invalid_window",
        "hours_exceeded",
        "budget_exceeded",
        "metrics_mismatch",
        "invalid_agreement",
    },
}


def create_app(*, role: Role | None = None, tools: StdioTools | None = None,
               access: "SharedAccess | None" = None) -> FastAPI:
    if access is not None and role is not None:
        raise ValueError("Choose one authentication mode")
    client = tools if tools is not None else StdioTools(server_parameters())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            await client.close()

    app = FastAPI(title="Віртуальна кафедра", lifespan=lifespan,
                  openapi_url=None if access else "/openapi.json")
    api = APIRouter(prefix="/api/v2")

    if access is not None:
        access.install(app)
    else:
        @app.middleware("http")
        async def private_mode(request: Request, call_next):
            if role not in ("head", "education", "research"):
                return JSONResponse({"detail": "unauthenticated"}, status_code=401)
            request.state.role = role
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        return JSONResponse({"detail": "invalid_input"}, status_code=422)

    @app.exception_handler(ToolError)
    async def tool_error(request, exc):
        for status, codes in ERRORS.items():
            if exc.code in codes:
                return JSONResponse({"detail": exc.code}, status_code=status)
        return JSONResponse({"detail": "mcp_unavailable"}, status_code=503)

    async def read_model(model, name, field, **arguments):
        payload = await client.call(name, field, **arguments)
        try:
            return TypeAdapter(model).validate_python(payload)
        except ValidationError as exc:
            raise ToolError() from exc

    def view(request: Request, run: Run) -> RunView:
        current = request.state.role
        active = access.active(request, run.run_id) if access else [current]
        return RunView(**run.model_dump(), my_role=current, active_roles=active)

    @api.get("/me")
    async def me(request: Request):
        return {"my_role": request.state.role}

    @api.get("/scenarios")
    async def scenarios() -> list[CatalogItem]:
        catalog = await read_model(list[CatalogItem], "list_scenarios", "scenarios")
        available = [row for row in catalog if row.id in SCENARIO_WINDOWS]
        if len({row.id for row in available}) != len(available):
            raise ToolError()
        return available

    @api.post("/runs", status_code=201)
    async def create_run(request: Request, body: CreateRun) -> RunView:
        if request.state.role != "head":
            raise HTTPException(403, "forbidden")
        if body.scenario_id not in SCENARIO_WINDOWS:
            raise HTTPException(404, "not_found")
        scenario = await read_model(Scenario, "get_scenario", "scenario", scenario_id=body.scenario_id)
        if scenario.id != body.scenario_id:
            raise ToolError()
        try:
            plans = [make_plan(scenario, key) for key in ("A", "B")]
        except EmptyPlan:
            raise HTTPException(422, "empty_plan") from None
        # Стандартний запит зберігає сумісність із MCP S2/S3.1.
        mode_args = {"mode": body.mode} if body.mode == "human_first" else {}
        run = await read_model(
            Run,
            "create_run",
            "run",
            scenario_id=scenario.id,
            rules_version=MCP_RULES_VERSION,
            proposals=[p.model_dump(mode="json") for p in plans],
            actor_role=request.state.role,
            **mode_args,
        )
        if run.scenario != scenario or run.mode != body.mode or run.revision != 0:
            raise ToolError()
        if run.proposals != (plans if body.mode == "standard" else []):
            raise ToolError()
        return view(request, run)

    def check_snapshot(run_id: UUID, run: Run) -> Run:
        if run.run_id != run_id:
            raise ToolError()
        try:
            for plan in run.proposals:
                validate_plan(run.scenario, plan)
        except InvalidPlan as exc:
            raise ToolError() from exc
        return run

    async def load_run(run_id: UUID) -> Run:
        run = await read_model(Run, "get_run", "run", run_id=str(run_id))
        return check_snapshot(run_id, run)

    @api.get("/runs/{run_id}")
    async def get_run(request: Request, run_id: UUID) -> RunView:
        return view(request, await load_run(run_id))

    async def editable_run(request: Request, run_id: UUID) -> Run:
        if request.state.role != "head":
            raise HTTPException(403, "forbidden")
        run = await load_run(run_id)
        if run.manual.status == "fixed":
            raise HTTPException(409, "manual_fixed")
        return run

    # Усі приватні виклики нижче доступні тільки після перевірки head
    # в editable_run або chat_run. Параметри з браузера ролі не задають.
    async def read_draft(request: Request, run: Run) -> Draft:
        draft = await read_model(
            Draft, "get_manual_draft", "draft", run_id=str(run.run_id), actor_role=request.state.role
        )
        return verify_draft(run, draft)

    board = APIRouter(prefix="/runs/{run_id}/manual")

    @board.get("")
    async def get_manual(request: Request, run: Run = Depends(editable_run)) -> Draft:
        return await read_draft(request, run)

    @board.post("/preview")
    async def preview_manual(body: ManualInput, run: Run = Depends(editable_run)) -> Preview:
        return preview(run, body)

    @board.put("")
    async def save_manual(request: Request, body: SaveDraft, run: Run = Depends(editable_run)) -> Draft:
        check_versions(run, await read_draft(request, run), body)
        preview(run, body)
        saved = await read_model(
            Draft, "save_manual_draft", "draft", run_id=str(run.run_id), actor_role=request.state.role,
            **body.model_dump(mode="json"),
        )
        if (
            saved.draft_revision != body.expected_draft_revision + 1
            or saved.source != body.source
            or saved.assignments != body.assignments
        ):
            raise ToolError()
        return verify_draft(run, saved)

    @board.post("/finalize")
    async def finalize_manual(request: Request, body: Versions, run: Run = Depends(editable_run)) -> RunView:
        draft = await read_draft(request, run)
        check_versions(run, draft, body)
        candidate = manual_plan(run, draft)
        # MCP повторно звіряє обидві версії під блокуванням у транзакції.
        result = await read_model(
            Run, "finalize_manual_plan", "run", run_id=str(run.run_id), actor_role=request.state.role,
            candidate=candidate.model_dump(mode="json"), **body.model_dump(),
        )
        check_snapshot(run.run_id, result)
        require_plans_visible(result)
        if (
            result.mode != run.mode or result.scenario != run.scenario
            or result.revision != run.revision + 1 or result.manual.status != "fixed"
            or result.manual.source != draft.source or result.proposals[2] != candidate
            or (run.plans_visible and [p for p in result.proposals if p.plan_id != "D"] != run.proposals)
        ):
            raise ToolError()
        return view(request, result)

    async def chat_run(request: Request, run_id: UUID) -> Run:
        if request.state.role != "head":
            raise HTTPException(403, "forbidden")
        run = await load_run(run_id)
        require_plans_visible(run)
        return run

    @app.get("/chat", include_in_schema=False)
    async def chat_page(request: Request, run: UUID):
        await chat_run(request, run)
        template = (ROOT / "agents" / "chat.html").read_text(encoding="utf-8")
        return HTMLResponse(template.replace("__RUN__", str(run)), headers={
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
            "Referrer-Policy": "no-referrer",
        })

    @app.get("/chat/{asset}", include_in_schema=False)
    async def chat_assets(request: Request, asset: str, run: UUID):
        if asset not in ("chat.css", "chat.js"):
            raise HTTPException(404, "not_found")
        await chat_run(request, run)
        return FileResponse(ROOT / "agents" / asset)

    async def read_chat(request: Request, run: Run) -> Dialogue:
        dialog = await read_model(Dialogue, "get_dialogue", "dialogue",
                                  run_id=str(run.run_id), actor_role=request.state.role)
        return dialog.verify(run)

    @api.get("/runs/{run_id}/chat")
    async def get_chat(request: Request, response: Response, run: Run = Depends(chat_run)) -> Dialogue:
        response.headers["X-Chat-Provider"] = provider()
        return await read_chat(request, run)

    @api.post("/runs/{run_id}/chat/messages")
    async def message(request: Request, body: Submission, response: Response, run: Run = Depends(chat_run)) -> Dialogue:
        dialog = await read_chat(request, run)
        if dialog.repeated(body):
            return dialog
        turn = respond(run, dialog, body)
        response.headers["X-Chat-Provider"] = await suggest_question(turn, body)
        # За час відповіді моделі версія могла змінитись. Остаточна звірка в MCP.
        saved = await read_model(Dialogue, "append_turn", "dialogue", **turn.arguments(body))
        if saved.run_id != run.run_id or saved.revision <= run.revision or not saved.repeated(body):
            raise ToolError()
        return saved

    api.include_router(board)
    app.include_router(api)
    app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
    return app


app = create_app(role=os.getenv("AGENTS_S2_ROLE"))
