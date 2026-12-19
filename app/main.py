import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException

from .policies import require_access, visible_students
from .registry import TOOLS
from .repository import Repository
from .schemas import Call, Student, ToolError


def failure(code, message):
    return JSONResponse({"ok": False, "error": {"code": code, "message": message}})


def create_app(repository=None):
    enable_docs = os.getenv("ALCOVIA_ENABLE_DOCS") == "true"
    api = FastAPI(
        title="Alcovia Tool Service",
        docs_url="/docs" if enable_docs else None,
        openapi_url="/openapi.json" if enable_docs else None,
        redoc_url=None,
    )
    repo = repository or Repository()

    @api.exception_handler(HTTPException)
    async def protocol_error(request: Request, exc):
        if exc.status_code == 404:
            return failure("not_found", "Unknown route. See GET /tools.")
        return failure("invalid_request", "Check request method and JSON encoding.")

    @api.exception_handler(RequestValidationError)
    async def malformed(request: Request, exc):
        return failure("invalid_request", "Check caller_id, role and args.")

    @api.exception_handler(ToolError)
    async def refused(request: Request, exc):
        return failure(exc.code, exc.message)

    @api.exception_handler(OSError)
    async def storage_error(request: Request, exc):
        return failure("invalid_request", "Could not save the change. Check storage before retrying.")

    @api.get("/tools")
    def discover():
        guidance = (" Teens can act for themselves, parents for linked children and coaches "
                    "for assigned students. Stop on forbidden, "
                    "check IDs on not_found, correct invalid_request and ask for help "
                    "on needs_clarification.")
        return [{"name": name, "description": tool.description + guidance,
                 "parameters": tool.args.model_json_schema(by_alias=True)}
                for name, tool in TOOLS.items()]

    @api.post("/reset")
    def reset():
        with repo.lock:
            repo.reset()
        return {"ok": True, "data": {}}

    @api.post("/tools/{tool_name}")
    def invoke(tool_name: str, call: Call):
        with repo.lock:
            scope = visible_students(repo, call)
            tool = TOOLS.get(tool_name)
            if not tool:
                raise ToolError("not_found", "Unknown tool. See GET /tools.")
            try:
                args = tool.args.model_validate(call.args)
            except ValidationError:
                raise ToolError("invalid_request", "Check required arguments and formats in GET /tools.")
            if isinstance(args, Student):
                require_access(scope, args.student_id)
            return {"ok": True, "data": tool.handler(repo, call, args, scope)}

    return api


app = create_app()
