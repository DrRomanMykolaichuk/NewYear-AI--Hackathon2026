"""Приватний запуск S3.1 з кореня репозиторію: python -m uvicorn agents.app:app."""

import os
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import TypeAdapter, ValidationError

from .evaluation import InvalidPlan, validate_plan
from .gateway import ROOT, StdioTools, ToolError, server_parameters
from .models import (
    MCP_RULES_VERSION,
    SCENARIO_WINDOWS,
    CatalogItem,
    CreateRun,
    Role,
    Run,
    RunView,
    Scenario,
)
from .planner import EmptyPlan, make_plan

ERRORS = {
    401: {"unauthenticated"},
    403: {"forbidden"},
    404: {"not_found"},
    409: {"stale_revision", "finished", "duplicate_turn", "chat_open"},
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


def create_app(*, role: Role | None = None, tools: StdioTools | None = None) -> FastAPI:
    client = tools if tools is not None else StdioTools(server_parameters())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            await client.close()

    app = FastAPI(title="Віртуальна кафедра · S3.1", lifespan=lifespan)
    api = APIRouter(prefix="/api/v2")

    @app.middleware("http")
    async def private_mode(request: Request, call_next):
        # Локальна імітація для одного оператора. Немає ролі з браузера.
        if role not in ("head", "education", "research"):
            return JSONResponse({"detail": "unauthenticated"}, status_code=401)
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

    def view(run: Run) -> RunView:
        # До S5 активний лише оператор цієї приватної інсталяції.
        return RunView(**run.model_dump(), my_role=role, active_roles=[role])

    @api.get("/me")
    async def me():
        return {"my_role": role}

    @api.get("/scenarios")
    async def scenarios() -> list[CatalogItem]:
        catalog = await read_model(list[CatalogItem], "list_scenarios", "scenarios")
        available = [row for row in catalog if row.id in SCENARIO_WINDOWS]
        if len({row.id for row in available}) != len(available):
            raise ToolError()
        return available

    @api.post("/runs", status_code=201)
    async def create_run(body: CreateRun) -> RunView:
        if role != "head":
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
        run = await read_model(
            Run,
            "create_run",
            "run",
            scenario_id=scenario.id,
            rules_version=MCP_RULES_VERSION,
            proposals=[p.model_dump(mode="json") for p in plans],
            actor_role=role,
        )
        if run.scenario != scenario or run.proposals != plans:
            raise ToolError()
        return view(run)

    @api.get("/runs/{run_id}")
    async def get_run(run_id: UUID) -> RunView:
        run = await read_model(Run, "get_run", "run", run_id=str(run_id))
        if run.run_id != run_id:
            raise ToolError()
        try:
            for plan in run.proposals:
                validate_plan(run.scenario, plan)
        except InvalidPlan as exc:
            raise ToolError() from exc
        return view(run)

    app.include_router(api)
    app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
    return app


app = create_app(role=os.getenv("AGENTS_S2_ROLE"))
