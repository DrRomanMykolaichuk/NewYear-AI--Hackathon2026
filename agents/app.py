"""Приватний запуск S4 з кореня репозиторію: python -m uvicorn agents.app:app."""

import asyncio
import os
import re
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING
from uuid import UUID

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import TypeAdapter, ValidationError

from .analysis import AnalysisContext, analyze
from .decisions import check_choice, check_write
from .creation import Conditions, actor_ref, creation_args, verify_operation
from .coach import provider, suggest_question
from .dialogue import Dialogue, Submission, respond
from .events import Event, EventPreview, EventRequest, replan, verify_change
from .evaluation import InvalidPlan, validate_plan
from .gateway import ROOT, StdioTools, ToolError, server_parameters
from .manual import check_versions, manual_plan, preview, require_plans_visible, verify_draft
from .models import (
    MCP_RULES_VERSION,
    SCENARIO_WINDOWS,
    CatalogItem,
    Choice,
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
    WeightPreview,
)
from .poll import local_writer, phrase
from .planner import EmptyPlan, make_plan

if TYPE_CHECKING:
    from .shared import SharedAccess

ERRORS = {
    401: {"unauthenticated"},
    403: {"forbidden"},
    404: {"not_found"},
    409: {
        "stale_revision", "stale_draft", "manual_fixed", "manual_required",
        "finished", "duplicate_turn", "chat_open", "creation_conflict", "exercise_locked", "event_exists",
    },
    422: {
        "invalid_input",
        "invalid_weights",
        "invalid_event",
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
                return JSONResponse({"detail": "unauthenticated"}, status_code=401, headers={"Cache-Control": "no-store"})
            if role != "head" and re.fullmatch(r"/api/v2/runs/[^/]+/manual(?:/.*)?", request.url.path):
                return JSONResponse({"detail": "forbidden"}, status_code=403, headers={"Cache-Control": "no-store"})
            request.state.role = role
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        fields = {tuple(e["loc"][:2]) for e in exc.errors()}
        code = "invalid_weights" if ("body", "weights") in fields else "invalid_input"
        if ("body", "event_code") in fields:
            code = "invalid_event"
        return JSONResponse({"detail": code}, status_code=422)

    @app.exception_handler(ToolError)
    async def tool_error(request, exc):
        for status, codes in ERRORS.items():
            if exc.code in codes:
                return JSONResponse({"detail": exc.code}, status_code=status)
        return JSONResponse({"detail": "mcp_unavailable"}, status_code=503)

    async def read_model(model, name, field, *, caller=None, **arguments):
        if caller is not None and isinstance(client, StdioTools):
            arguments["_caller"] = (actor_ref(caller), caller.state.role)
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

    # Спільний сайт має один процес. Серіалізуємо лише створення з ключем,
    # транзакція й унікальність у PostgreSQL залишаються обов'язковими.
    creation_lock = asyncio.Lock()

    async def recovered(request: Request, key: dict) -> Run:
        run = await read_model(Run, "get_creation", "run", actor_role=request.state.role, **key)
        return check_snapshot(run.run_id, run)

    @api.get("/run-creations/current")
    async def recover_run(request: Request) -> RunView:
        key = creation_args(request, required=True)
        return view(request, await recovered(request, key))

    @api.post("/runs", status_code=201)
    async def create_run(request: Request, body: CreateRun, response: Response) -> RunView:
        if "exercise_id" in body.model_fields_set and not body.exercise_id:
            raise HTTPException(422, "invalid_input")
        key = creation_args(request, required=body.exercise_id is not None)
        if not key:
            return await create_new(request, body, key)
        async with creation_lock:
            try:
                existing = await recovered(request, key)
            except ToolError as exc:
                if exc.code != "not_found":
                    raise
            else:
                verify_operation(existing, body)
                # get_creation не розкриває exercise_id. На відомому ключі
                # create_run звіряє ВСІ параметри до валідації планів (#30).
                # Порожній список унеможливлює створення в разі втрати прив’язки.
                current = await read_model(
                    Run, "create_run", "run", **body.model_dump(mode="json", exclude_none=True),
                    rules_version=MCP_RULES_VERSION, proposals=[], actor_role=request.state.role, **key,
                )
                verify_operation(current, body)
                if current.revision < existing.revision or current.scenario != existing.scenario:
                    raise ToolError()
                response.status_code = 200
                return view(request, check_snapshot(existing.run_id, current))
            return await create_new(request, body, key)

    async def create_new(request: Request, body: CreateRun, key: dict) -> RunView:
        if body.scenario_id not in SCENARIO_WINDOWS:
            raise HTTPException(404, "not_found")
        if body.exercise_id is not None:
            exercise_id = str(body.exercise_id)
            assigned = await read_model(
                Conditions, "get_exercise_conditions", ("scenario", "mode"), exercise_id=exercise_id,
                actor_ref=actor_ref(request), actor_role=request.state.role,
            )
            if assigned.mode != body.mode:
                raise ToolError("exercise_locked")
            if assigned.scenario.id != body.scenario_id:
                raise ToolError("not_found")
            scenario = assigned.scenario
            key = {**key, "exercise_id": exercise_id}
        else:
            scenario = await read_model(Scenario, "get_scenario", "scenario", scenario_id=body.scenario_id)
        if scenario.id != body.scenario_id:
            raise ToolError()
        try:
            plans = [make_plan(scenario, key) for key in ("A", "B")]
        except EmptyPlan:
            raise HTTPException(422, "empty_plan") from None
        # Стандартний запит зберігає сумісність із MCP S2/S3.1.
        mode_args = {"mode": body.mode} if body.mode == "human_first" else {}
        if body.weights is not None:
            mode_args["weights"] = body.weights.model_dump()
        run = await read_model(
            Run,
            "create_run",
            "run",
            scenario_id=scenario.id,
            rules_version=MCP_RULES_VERSION,
            proposals=[p.model_dump(mode="json") for p in plans],
            actor_role=request.state.role,
            caller=request, **key, **mode_args,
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

    async def load_run(request: Request, run_id: UUID) -> Run:
        run = await read_model(Run, "get_run", "run", run_id=str(run_id), caller=request)
        return check_snapshot(run_id, run)

    @api.get("/runs/{run_id}")
    async def get_run(request: Request, run_id: UUID) -> RunView:
        return view(request, await load_run(request, run_id))

    @api.get("/runs/{run_id}/event")
    async def event_link(request: Request, run_id: UUID) -> Event:
        link = await read_model(Event, "get_event", "event", run_id=str(run_id),
                                actor_ref=actor_ref(request), actor_role=request.state.role)
        if run_id not in (link.parent_run_id, link.child_run_id):
            raise ToolError()
        return link

    @api.post("/runs/{run_id}/events", status_code=201)
    async def apply_event(request: Request, run_id: UUID, body: EventRequest, response: Response) -> RunView:
        key = creation_args(request, required=True)
        args = dict(run_id=str(run_id), actor_role=request.state.role, **body.model_dump())
        async with creation_lock:
            try:
                existing = await recovered(request, key)
            except ToolError as exc:
                if exc.code != "not_found":
                    raise
            else:
                # Match the full operation under the same lock as the original
                # write, before looking at any later revision of the parent.
                current = await read_model(Run, "create_event_run", "run", **args, **key,
                                           event_version="event-v1", proposals=[])
                response.status_code = 200
                return view(request, check_snapshot(existing.run_id, current))

            parent = await load_run(request, run_id)
            preview = await read_model(EventPreview, "preview_event", ("scenario", "event_version", "changes"),
                                       actor_ref=key["actor_ref"], **args)
            verify_change(parent.scenario, preview.scenario, body.event_code, preview.changes)
            plans = replan(preview.scenario)
            child = await read_model(Run, "create_event_run", "run", **args, **key,
                                     event_version=preview.event_version,
                                     proposals=[p.model_dump(mode="json") for p in plans])
            if (child.run_id == run_id or child.mode != parent.mode or child.scenario != preview.scenario
                    or child.revision != 0 or child.status != "open" or child.manual.status != "pending"
                    or child.proposals != (plans if parent.mode == "standard" else [])):
                raise ToolError()
            return view(request, check_snapshot(child.run_id, child))

    async def choice(request: Request, run_id: UUID, body: Choice, *, approve: bool) -> RunView:
        current = request.state.role
        if (current == "head") != approve:
            raise ToolError("forbidden")
        run = await load_run(request, run_id)
        check_choice(run, body, approve=approve)
        tool = "commit_turn" if approve else "save_recommendation"
        saved = await read_model(Run, tool, "run", run_id=str(run_id), caller=request,
                                 actor_role=current, **body.model_dump())
        check_snapshot(run_id, saved)
        check_write(run, saved, body, current)
        return view(request, saved)

    @api.put("/runs/{run_id}/recommendation")
    async def recommend(request: Request, run_id: UUID, body: Choice) -> RunView:
        return await choice(request, run_id, body, approve=False)

    @api.post("/runs/{run_id}/turns")
    async def approve_plan(request: Request, run_id: UUID, body: Choice) -> RunView:
        return await choice(request, run_id, body, approve=True)

    async def analysis(request: Request, run_id: UUID, trial: WeightPreview | None = None):
        run = await load_run(request, run_id)
        require_plans_visible(run)
        snapshot = await read_model(AnalysisContext, "get_analysis_context", "context",
                                    run_id=str(run_id), actor_role=request.state.role, actor_ref=actor_ref(request))
        result = analyze(run, snapshot, trial.weights if trial else None)
        if access:
            access.active(request, run_id)
        return result

    @api.get("/runs/{run_id}/analysis")
    async def published_analysis(request: Request, run_id: UUID):
        return await analysis(request, run_id)

    @api.post("/runs/{run_id}/analysis/preview")
    async def preview_analysis(request: Request, run_id: UUID, body: WeightPreview):
        return await analysis(request, run_id, body)

    async def editable_run(request: Request, run_id: UUID) -> Run:
        if request.state.role != "head":
            raise HTTPException(403, "forbidden")
        run = await load_run(request, run_id)
        if run.status != "open":
            raise HTTPException(409, "finished")
        if run.manual.status == "fixed":
            raise HTTPException(409, "manual_fixed")
        return run

    # Усі приватні виклики нижче доступні тільки після перевірки head
    # в editable_run або chat_run. Параметри з браузера ролі не задають.
    async def read_draft(request: Request, run: Run) -> Draft:
        draft = await read_model(
            Draft, "get_manual_draft", "draft", run_id=str(run.run_id), actor_role=request.state.role, caller=request
        )
        verify_draft(run, draft)
        if access:
            access.active(request, run.run_id)
        return draft

    board = APIRouter(prefix="/runs/{run_id}/manual")

    @board.get("")
    async def get_manual(request: Request, run_id: UUID) -> Draft:
        run = await editable_run(request, run_id)
        return await read_draft(request, run)

    @board.post("/preview")
    async def preview_manual(request: Request, body: ManualInput, run_id: UUID) -> Preview:
        run = await editable_run(request, run_id)
        return preview(run, body)

    @board.put("")
    async def save_manual(request: Request, body: SaveDraft, run_id: UUID) -> Draft:
        run = await editable_run(request, run_id)
        check_versions(run, await read_draft(request, run), body)
        preview(run, body)
        saved = await read_model(
            Draft, "save_manual_draft", "draft", run_id=str(run.run_id), actor_role=request.state.role, caller=request,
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
    async def finalize_manual(request: Request, body: Versions, run_id: UUID) -> RunView:
        run = await editable_run(request, run_id)
        draft = await read_draft(request, run)
        check_versions(run, draft, body)
        candidate = manual_plan(run, draft)
        # MCP повторно звіряє обидві версії під блокуванням у транзакції.
        result = await read_model(
            Run, "finalize_manual_plan", "run", run_id=str(run.run_id), actor_role=request.state.role, caller=request,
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
        run = await load_run(request, run_id)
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
                                  run_id=str(run.run_id), actor_role=request.state.role, caller=request)
        dialog.verify(run)
        if access:
            access.active(request, run.run_id)
        return dialog

    @api.get("/runs/{run_id}/chat", response_model_exclude_unset=True)
    async def get_chat(request: Request, response: Response, run: Run = Depends(chat_run)) -> Dialogue:
        response.headers["X-Chat-Provider"] = provider()
        return await read_chat(request, run)

    @api.post("/runs/{run_id}/chat/messages", response_model_exclude_unset=True)
    async def message(request: Request, body: Submission, response: Response, run: Run = Depends(chat_run)) -> Dialogue:
        dialog = await read_chat(request, run)
        if dialog.repeated(body):
            return dialog
        if run.status != "open":
            raise ToolError("finished")
        turn = respond(run, dialog, body)
        if turn.poll:
            response.headers["X-Chat-Provider"] = "rules"
            if access is None and provider() == "ollama":
                writer = local_writer(os.environ["AGENTS_OLLAMA_MODEL"])
                results = await phrase(turn.poll, writer)
                for reply in turn.replies:
                    reply["text"], reply["source"] = results[reply["author"]]
                response.headers["X-Chat-Provider"] = "poll"
        else:
            response.headers["X-Chat-Provider"] = await suggest_question(turn, body)
        # За час відповіді моделі версія могла змінитись. Остаточна звірка в MCP.
        saved = await read_model(Dialogue, "append_turn", "dialogue", caller=request, **turn.arguments(body))
        if saved.run_id != run.run_id or saved.revision <= run.revision or not saved.repeated(body):
            raise ToolError()
        return saved

    api.include_router(board)
    app.include_router(api)
    app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
    return app


app = create_app(role=os.getenv("AGENTS_S2_ROLE"))
