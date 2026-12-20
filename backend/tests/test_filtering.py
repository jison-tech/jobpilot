from app.services.filtering import evaluate_hard_filters

CITIES = ["Chennai", "Bengaluru", "Bangalore", "Coimbatore"]


def test_accepts_2027_fresher_ai_role_in_chennai():
    res = evaluate_hard_filters(
        title="AI Engineer - 2027 Graduate",
        location="Chennai, India",
        jd_text="Exciting role for 2027 batch freshers with Python and LLMs.",
        target_cities=CITIES,
    )
    assert res.passed is True
    assert res.role_category == "AI Engineer"
    assert res.eligibility_status == "eligible"


def test_accepts_bangalore_frontend_fresher():
    res = evaluate_hard_filters(
        title="Frontend Developer Intern (React)",
        location="Bangalore, Karnataka",
        jd_text="0-1 years experience in React and TypeScript.",
        target_cities=CITIES,
    )
    assert res.passed is True
    assert res.role_category == "Frontend Developer"


def test_accepts_coimbatore_python_dev():
    res = evaluate_hard_filters(
        title="Junior Python Developer",
        location="Coimbatore, Tamil Nadu",
        jd_text="Fresher welcome. FastAPI and SQL.",
        target_cities=CITIES,
    )
    assert res.passed is True
    assert res.role_category == "Python Developer"


def test_rejects_senior_and_high_yoe():
    r1 = evaluate_hard_filters("Senior ML Engineer", "Bengaluru", "5+ years exp", CITIES)
    assert r1.passed is False
    r2 = evaluate_hard_filters("Python Developer", "Chennai", "Minimum 4 years of experience required.", CITIES)
    assert r2.passed is False


def test_rejects_non_target_location_and_us_remote():
    r1 = evaluate_hard_filters("ML Engineer - Fresher", "London, UK", "Fresher", CITIES)
    assert r1.passed is False
    r2 = evaluate_hard_filters("Frontend Developer", "Remote - US Only", "React", CITIES, allow_remote_india=True)
    assert r2.passed is False
