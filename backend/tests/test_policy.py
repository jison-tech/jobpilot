from app.services.policy import detect_ats_type, get_policy_mode, is_automation_allowed


def test_restricted_portals_are_manual_only():
    urls = [
        "https://www.linkedin.com/jobs/view/123456/",
        "https://www.naukri.com/job-listings-ai-engineer-chennai",
        "https://internshala.com/internship/detail/python-dev",
        "https://in.indeed.com/viewjob?jk=abc",
        "https://wellfound.com/jobs/999",
        "https://www.glassdoor.co.in/job-listing/ml",
    ]
    for u in urls:
        assert get_policy_mode(u) == "manual_only", f"Expected manual_only for {u}"
        assert is_automation_allowed(u) is False


def test_public_ats_boards_are_api_supported():
    assert get_policy_mode("https://boards.greenhouse.io/razorpay/jobs/42") == "api_supported"
    assert detect_ats_type("https://boards.greenhouse.io/razorpay/jobs/42") == "greenhouse"
    assert get_policy_mode("https://jobs.lever.co/cred/abc-123") == "api_supported"
    assert detect_ats_type("https://jobs.lever.co/cred/abc-123") == "lever"
    assert get_policy_mode("https://jobs.ashbyhq.com/sarvam/xyz") == "api_supported"
    assert detect_ats_type("https://jobs.ashbyhq.com/sarvam/xyz") == "ashby"
