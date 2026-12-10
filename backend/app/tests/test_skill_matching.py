from backend.app.services.skills import evaluate_skill_match, extract_skills_from_text


def test_aliases_nodejs_postgres_k8s():
    found = extract_skills_from_text("Worked with NodeJS, PostgreSQL, and K8s clusters.")
    assert "node.js" in found
    assert "postgres" in found
    assert "kubernetes" in found


def test_special_symbol_skills_cpp_csharp_dotnet_nodejs():
    found = extract_skills_from_text("Core stack: C++, C#, .NET, and Node.js services.")
    assert "c++" in found
    assert "c#" in found
    assert ".net" in found
    assert "node.js" in found


def test_java_does_not_match_javascript():
    found = extract_skills_from_text("Built UIs with JavaScript and TypeScript.")
    assert "javascript" in found
    assert "java" not in found


def test_matched_missing_must_nice_and_extra_skills():
    job_skills = [
        {"skill_name": "python", "must_have": True},
        {"skill_name": "fastapi", "must_have": True},
        {"skill_name": "docker", "must_have": False},
        {"skill_name": "aws", "must_have": False},
    ]
    res = evaluate_skill_match(
        "Built Python APIs with Docker and Kubernetes.",
        job_skills=job_skills,
    )
    assert res["matched_must_have"] == ["python"]
    assert res["missing_must_have"] == ["fastapi"]
    assert res["matched_nice_to_have"] == ["docker"]
    assert res["missing_nice_to_have"] == ["aws"]
    assert "kubernetes" in res["extra_skills"]
    assert res["must_have_ratio"] == "1/2"


def test_missing_must_have_flag_and_weighted_coverage():
    job_skills = [
        {"skill_name": "python", "must_have": True},
        {"skill_name": "fastapi", "must_have": True},
        {"skill_name": "docker", "must_have": False},
    ]
    res = evaluate_skill_match(
        "Built REST APIs in Python and containerized with Docker.",
        job_skills=job_skills,
    )
    assert res["has_missing_must_have"] is True
    assert res["must_have_coverage"] == 50.0
    assert res["skill_coverage"] == 60.0
