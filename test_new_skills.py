import json

from backend.app.services.skills import (
    evaluate_skill_match,
    load_base_lexicon,
    load_skill_relationships,
)


resume = """
Professional Summary

Software engineer with backend development experience.

Technical Skills

Python, PostgreSQL, React, Git

Experience

Developed REST APIs using FastAPI and Python.
Deployed microservices using Amazon EKS.
Implemented automated unit tests using pytest.
Created CI/CD pipelines using GitHub Actions.
Designed and optimized PostgreSQL database queries.

Projects

Built machine learning models using XGBoost.
Developed data analysis dashboards using Power BI.

Currently learning Kubernetes.
Basic knowledge of Terraform.
No experience with Azure.
"""


job_skills = [

    {
        "skill_name": "Python",
        "must_have": True,
    },

    {
        "skill_name": "AWS",
        "must_have": True,
    },

    {
        "skill_name": "PostgreSQL",
        "must_have": True,
    },

    {
        "skill_name": "Unit Testing",
        "must_have": True,
    },

    {
        "skill_name": "CI/CD",
        "must_have": True,
    },

    {
        "skill_name": "Machine Learning",
        "must_have": False,
    },

    {
        "skill_name": "Kubernetes",
        "must_have": False,
    },

    {
        "skill_name": "Terraform",
        "must_have": False,
    },

    {
        "skill_name": "Azure",
        "must_have": False,
    },

]


lexicon = load_base_lexicon()

relationships = load_skill_relationships()

result = evaluate_skill_match(
    resume_text=resume,
    job_skills=job_skills,
    lexicon=lexicon,
)


print("=" * 65)

print("TALENTLENS - SKILL ENGINE TEST")

print("=" * 65)

print(
    "Total lexicon skills:",
    len(lexicon),
)

print(
    "Relationship categories:",
    len(relationships),
)

print(
    "Skill coverage:",
    result["skill_coverage"],
)

print(
    "Must-have coverage:",
    result["must_have_coverage"],
)

print(
    "Weighted must-have coverage:",
    result["weighted_must_have_coverage"],
)

print("\nDETAILED SKILL RESULTS\n")

for item in result["skill_evidence"]:

    print(
        f"{item['required_skill']:<25}"
        f"{item['score_percent']:>7.2f}%"
        f"   {item['match_type']:<12}"
        f"   {item['context_type']}"
    )

print("\nMATCHED SKILLS:")

print(result["matched_skills"])

print("\nMISSING SKILLS:")

print(result["missing_skills"])

print("\nPARTIAL SKILLS:")

print(result["partial_skills"])

print("\nRELATED MATCHES:")

print(
    json.dumps(
        result["related_matches"],
        indent=2,
    )
)

print("\nFULL RESULT:")

print(
    json.dumps(
        result,
        indent=2,
    )
)