"""S6.1. Стабільна прив'язка до перевіреного користувача, без пам'яті про спроби в HTTP."""

from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import HTTPException, Request

from .gateway import ToolError
from .models import CreateRun, Mode, Model, Run, Scenario


class Conditions(Model):
    scenario: Scenario
    mode: Mode


def actor_ref(request: Request) -> str:
    # У приватному режимі є лише один синтетичний користувач кожної ролі.
    return getattr(request.state, "actor_ref", "private-" + request.state.role)


def pseudonym(client_id: str, uid: int) -> str:
    # Внутрішній ідентифікатор не є секретом чи доказом авторизації.
    return str(uuid5(NAMESPACE_URL, f"department/github/{client_id}/{uid}"))


def creation_args(request: Request, *, required: bool) -> dict:
    if request.state.role != "head":
        raise HTTPException(403, "forbidden")
    values = request.headers.getlist("idempotency-key")
    if not values and not required:
        return {}
    try:
        key = UUID(values[0])
        if len(values) != 1 or str(key) != values[0].lower() or not key.int:
            raise ValueError
    except (IndexError, ValueError):
        raise HTTPException(422, "invalid_input") from None
    return {"creation_id": str(key), "actor_ref": actor_ref(request)}


def verify_operation(run: Run, body: CreateRun) -> None:
    # Це лише публічна частина перевірки. Відповідність exercise_id перевіряє MCP.
    if (run.scenario.id, run.mode) != (body.scenario_id, body.mode):
        raise ToolError("creation_conflict")
