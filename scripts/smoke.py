"""Real HTTP check against an explicitly selected local demo instance."""
import argparse
import time
import httpx

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8000")
parser.add_argument("--allow-paid", action="store_true", help="Explicitly permit a paid model request")
args = parser.parse_args()
with httpx.Client(base_url=args.url, timeout=30) as client:
    response = client.post("/api/auth/login", json={"email": "demo@careerflow.local", "password": "DemoCareer2026!"})
    response.raise_for_status()
    resumes = client.get("/api/resumes").raise_for_status().json()
    vacancies = client.get("/api/vacancies").raise_for_status().json()
    assert resumes and vacancies
    provider = client.get("/api/meta").raise_for_status().json()["analysis_provider"]
    if provider in {"stub", "demo"} or args.allow_paid:
        analysis = client.post("/api/analyses", json={"version_id": resumes[0]["current_version_id"], "vacancy_id": vacancies[0]["id"]}).raise_for_status().json()
        for _ in range(20):
            result = client.get("/api/analyses/" + analysis["id"]).raise_for_status().json()
            if result["status"] in {"failed", "completed"}:
                break
            time.sleep(.5)
        assert result["status"] == "completed", result
    else:
        print("SKIP paid analysis: use --allow-paid explicitly")
    pdf = client.get("/api/versions/" + resumes[0]["current_version_id"] + "/export").raise_for_status()
    assert pdf.content.startswith(b"%PDF")
    print("PASS: login, resume list, vacancies and PDF export; analysis runs only for stub or explicit permission")
