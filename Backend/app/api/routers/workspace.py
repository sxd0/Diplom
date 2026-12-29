import json

from fastapi import APIRouter, Depends, Response

from app.api.dependencies import get_accounts, get_user, get_workspace
from app.api.presenters import output

router = APIRouter()


@router.get("/dashboard", tags=["dashboard"])
def dashboard(user=Depends(get_user), service=Depends(get_workspace)):
    result = service.dashboard(user.id)
    result["upcoming"] = [output(r) for r in result["upcoming"]]
    return result


@router.get("/account/export", tags=["account"])
def export_account(user=Depends(get_user), service=Depends(get_workspace)):
    payload = {
        kind: [output(r) for r in records]
        for kind, records in service.export_account(user.id).items()
    }
    return Response(
        json.dumps(payload, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="careerflow-data.json"'},
    )


@router.delete("/account", tags=["account"], status_code=204)
def delete_account(response: Response, user=Depends(get_user), accounts=Depends(get_accounts)):
    accounts.delete(user.id)
    response.delete_cookie("career_access", path="/")
