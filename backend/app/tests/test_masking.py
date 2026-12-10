from backend.app.services.masking import mask_personal_data


def test_mask_email():
    _, masked = mask_personal_data("Contact: jane.smith+work@example.co.in for details")
    assert "[EMAIL]" in masked
    assert "jane.smith" not in masked


def test_mask_phone_including_india_plus91():
    _, masked = mask_personal_data("Phone: +91-9876543210, Office: (415) 555-0199")
    assert masked.count("[PHONE]") == 2
    assert "9876543210" not in masked
    assert "555-0199" not in masked


def test_mask_urls_and_linkedin_github():
    _, masked = mask_personal_data(
        "Portfolio: https://janedoe.dev LinkedIn: https://www.linkedin.com/in/janedoe GitHub: https://github.com/janedoe"
    )
    assert "[URL]" in masked
    assert "[LINKEDIN]" in masked
    assert "[GITHUB]" in masked
    assert "janedoe" not in masked


def test_mask_address_and_pin_zip():
    _, masked = mask_personal_data("Address: 221B Baker Street, Bengaluru\nPIN 560001 and ZIP 94105-1234.")
    assert "[ADDRESS]" in masked
    assert "[ZIP]" in masked
    assert "560001" not in masked
    assert "94105-1234" not in masked


def test_mask_dob():
    _, masked = mask_personal_data("DOB: 14/08/1996")
    assert "[DOB]" in masked
    assert "14/08/1996" not in masked


def test_mask_age():
    _, masked = mask_personal_data("Age: 29 years")
    assert "[AGE]" in masked
    assert "29" not in masked


def test_mask_gender():
    _, masked = mask_personal_data("Gender: Female")
    assert "[GENDER]" in masked
    assert "Female" not in masked


def test_mask_nationality():
    _, masked = mask_personal_data("Nationality: Indian")
    assert "[NATIONALITY]" in masked
    assert "Indian" not in masked


def test_mask_religion_and_marital_status():
    _, masked = mask_personal_data("Religion: None\nMarital Status: Single")
    assert "[RELIGION]" in masked
    assert "[MARITAL_STATUS]" in masked
    assert "Single" not in masked


def test_mask_candidate_name_preserves_email_token():
    _, masked = mask_personal_data(
        "Name: John Doe\nEmail: john.doe@example.com",
        resume_name="John Doe",
        account_name="john.doe@example.com",
    )
    assert "[NAME]" in masked
    assert "[EMAIL]" in masked
    assert "John" not in masked
    assert "Doe" not in masked


def test_skills_titles_and_companies_survive_masking():
    text = (
        "Name: Priya Nair\n"
        "Senior Backend Engineer at Acme Systems Pvt Ltd.\n"
        "Skills: Python, FastAPI, PostgreSQL, Docker, Kubernetes."
    )
    _, masked = mask_personal_data(text, resume_name="Priya Nair")
    assert "Priya" not in masked
    assert "Senior Backend Engineer" in masked
    assert "Acme Systems Pvt Ltd" in masked
    assert "Python" in masked and "FastAPI" in masked and "Kubernetes" in masked
