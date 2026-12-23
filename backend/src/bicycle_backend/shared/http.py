from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError


def response(data, status=200, **headers):
    return JSONResponse({"data": data, "status": status}, status_code=status, headers=headers)


async def body(request: Request, model, media_type="application/json"):
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != media_type:
        raise HTTPException(415, "Expected JSON")
    try:
        value = await request.json()
    except ValueError:
        raise HTTPException(400, "Malformed JSON")
    try:
        return model.model_validate(value)
    except ValidationError:
        raise HTTPException(422, "Invalid fields")


def resource_identifier(value):
    from uuid import UUID
    try:
        identifier = UUID(value)
        if str(identifier) == value:
            return identifier
    except ValueError:
        pass
    raise HTTPException(404, "Resource not found")
