from copy import deepcopy
from io import BytesIO

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.infrastructure.seed import DEMO_CONTENT, DEMO_VACANCIES
from app.infrastructure.worker import process_one


def setup_documents(client):
    r = client.post("/api/resumes", json={"title": "Backend", "content": deepcopy(DEMO_CONTENT)})
    assert r.status_code == 201, r.text
    resume = r.json()
    v = client.post("/api/vacancies", json=DEMO_VACANCIES[0])
    assert v.status_code == 201, v.text
    return resume, v.json()


def test_full_adaptation_and_snapshot_workflow(authenticated, environment):
    c = authenticated
    resume, vacancy = setup_documents(c)
    source_id = resume["current_version_id"]
    a = c.post("/api/analyses", json={"version_id": source_id, "vacancy_id": vacancy["id"]})
    assert a.status_code == 202
    assert a.json()["status"] == "queued"
    assert process_one(environment[1])
    analysis = c.get("/api/analyses/" + a.json()["id"]).json()
    assert analysis["status"] == "completed"
    assert analysis["result"]["provider"] == "stub"
    kafka = next(m for m in analysis["result"]["matches"] if m["requirement"] == "Kafka")
    assert kafka["status"] == "not_documented"
    v2 = c.post(
        "/api/analyses/" + analysis["id"] + "/apply",
        json={"suggestion_ids": ["focus-summary"], "expected_revision": 1},
    )
    assert v2.status_code == 201, v2.text
    assert v2.json()["revision"] == 2
    assert c.get("/api/versions/" + source_id).json()["content"] == DEMO_CONTENT
    assert (
        c.post(
            "/api/analyses/" + analysis["id"] + "/apply",
            json={"suggestion_ids": ["focus-summary"], "expected_revision": 2},
        ).status_code
        == 409
    )
    app = c.post(
        "/api/applications", json={"version_id": v2.json()["id"], "vacancy_id": vacancy["id"]}
    )
    assert app.status_code == 201
    snapshot = app.json()["resume_snapshot"]
    changed = deepcopy(DEMO_CONTENT)
    changed["summary"] = "Совершенно новое описание, которое не должно попасть в старый отклик."
    assert (
        c.post(
            "/api/resumes/" + resume["id"] + "/versions",
            json={"content": changed, "expected_revision": 2},
        ).status_code
        == 201
    )
    updated_job = {
        **DEMO_VACANCIES[0],
        "title": "Новая должность",
        "expected_revision": vacancy["row_revision"],
    }
    assert c.put("/api/vacancies/" + vacancy["id"], json=updated_job).status_code == 200
    stored = c.get("/api/applications").json()[0]
    assert stored["resume_snapshot"] == snapshot
    assert stored["vacancy_snapshot"]["title"] == DEMO_VACANCIES[0]["title"]
    assert (
        c.patch(
            "/api/applications/" + app.json()["id"],
            json={"status": "interview", "expected_revision": app.json()["row_revision"]},
        ).status_code
        == 200
    )
    assert len(c.get("/api/applications/" + app.json()["id"] + "/events").json()) == 2


def test_stale_revision_rejected(authenticated):
    c = authenticated
    resume, _ = setup_documents(c)
    body = {"content": DEMO_CONTENT, "expected_revision": 1}
    assert c.post(f"/api/resumes/{resume['id']}/versions", json=body).status_code == 201
    assert c.post(f"/api/resumes/{resume['id']}/versions", json=body).status_code == 409


def test_tenant_isolation(authenticated, environment):
    resume, vacancy = setup_documents(authenticated)
    with TestClient(environment[0]) as other:
        other.post(
            "/api/auth/register",
            json={"email": "other@example.com", "password": "OtherPassword42!", "name": "Другой"},
        )
        assert other.get("/api/resumes").json() == []
        assert other.get("/api/resumes/" + resume["id"]).status_code == 404
        assert (
            other.get("/api/versions/" + resume["current_version_id"] + "/export").status_code
            == 404
        )
        assert (
            other.post(
                "/api/analyses",
                json={"version_id": resume["current_version_id"], "vacancy_id": vacancy["id"]},
            ).status_code
            == 404
        )
        assert (
            other.post(
                "/api/applications",
                json={"version_id": resume["current_version_id"], "vacancy_id": vacancy["id"]},
            ).status_code
            == 404
        )


def test_export_documents_cyrillic_and_import(authenticated):
    c = authenticated
    resume, _ = setup_documents(c)
    path = "/api/versions/" + resume["current_version_id"] + "/export"
    pdf = c.get(path)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert "Александр Смирнов" in "".join(
        p.extract_text() for p in PdfReader(BytesIO(pdf.content)).pages
    )
    docx = c.get(path + "?format=docx")
    assert docx.status_code == 200 and docx.content.startswith(b"PK")
    extracted = c.post("/api/documents/extract", files={"file": ("resume.docx", docx.content)})
    assert extracted.status_code == 200 and "PostgreSQL" in extracted.json()["text"]
    assert c.get(path + "?format=exe").status_code == 400


def test_account_delete_removes_documents(authenticated):
    c = authenticated
    resume, vacancy = setup_documents(c)
    c.post(
        "/api/applications",
        json={"version_id": resume["current_version_id"], "vacancy_id": vacancy["id"]},
    )
    assert c.get("/api/account/export").json()["resumes"]
    assert c.delete("/api/account").status_code == 204
    assert c.get("/api/resumes").status_code == 401


def test_origin_validation(authenticated):
    response = authenticated.post(
        "/api/resumes",
        headers={"Origin": "https://attacker.example"},
        json={"title": "x", "content": DEMO_CONTENT},
    )
    assert response.status_code == 403

    allowed = authenticated.post(
        "/api/resumes",
        headers={"Origin": "http://127.0.0.1:8000"},
        json={"title": "Swagger", "content": DEMO_CONTENT},
    )
    assert allowed.status_code == 201


def test_validation_duplicate_fact_ids(authenticated):
    content = deepcopy(DEMO_CONTENT)
    content["facts"].append(content["facts"][0])
    assert (
        authenticated.post("/api/resumes", json={"title": "x", "content": content}).status_code
        == 422
    )


def test_provider_failure_visible_and_not_silently_fallback(authenticated, environment):
    resume, vacancy = setup_documents(authenticated)
    a = authenticated.post(
        "/api/analyses",
        json={"version_id": resume["current_version_id"], "vacancy_id": vacancy["id"]},
    ).json()

    class BrokenProvider:
        def analyze(self, *_):
            raise RuntimeError("Provider unavailable")

    assert process_one(environment[1], BrokenProvider())
    result = authenticated.get("/api/analyses/" + a["id"]).json()
    assert result["status"] == "failed" and result["result"] is None


def test_login_logout_and_auth_required(client):
    assert client.get("/api/resumes").status_code == 401
    credentials = {"email": "auth@example.com", "password": "StrongPassword42!"}
    assert (
        client.post("/api/auth/register", json={**credentials, "name": "Пользователь"}).status_code
        == 201
    )
    assert client.post("/api/auth/logout", json={}).status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.post(
            "/api/auth/login", json={**credentials, "password": "WrongPassword42!"}
        ).status_code
        == 401
    )
    assert client.post("/api/auth/login", json=credentials).status_code == 200
