from datetime import UTC, datetime, timedelta

import pytest
from test_shortlist import mail

from app.api.v1.core import Preferences
from app.communications.job_mail import job_url, parse_alert
from app.discovery.academic import AcademicProfile, AcademicRequirements, assess, urgency_key
from app.discovery.schemas import ManualImportPayload
from app.discovery.service import DiscoveryService
from app.shortlist import eligible


def test_profile_criteria_and_incomplete_evidence():
    req = AcademicRequirements(
        degrees=["B.Tech"],
        branches=["CSE"],
        graduation_years=[2028],
        semesters=[5, 6],
        minimum_months=3,
        min_cgpa=7.0,
        complete=True,
    )
    profile = AcademicProfile(
        degree="Bachelor of Technology",
        branch="Computer Science and Engineering",
        graduation_year=2028,
        semester=5,
        available_months=3,
        cgpa=8,
    )
    assert assess(req, profile)[0] == "eligible"
    assert assess(req, profile.model_copy(update={"semester": 4}))[0] == "ineligible"
    assert assess(req, profile.model_copy(update={"cgpa": None}))[0] == "needs_review"
    assert assess(req.model_copy(update={"complete": False}), profile)[0] == "needs_review"
    assert assess(None, profile)[0] == "needs_review"


def test_local_filters_and_deadline_priority():
    service = DiscoveryService(use_db=False)
    profile = AcademicProfile(degree="B.Tech", semester=5)
    service._preferences["academic_profile"] = profile.model_dump()
    now = datetime.now(UTC)

    def add(name, days, host, semesters):
        return service.import_manual(
            ManualImportPayload(
                title="Software Engineer Intern",
                company=name,
                location="Bengaluru, India",
                description="Python, SQL",
                deadline=now + timedelta(days=days),
                host_type=host,
                academic_requirements=AcademicRequirements(
                    semesters=semesters,
                    complete=True,
                ),
            )
        )

    urgent = add("Synthetic Government", 1, "government", [5])
    later = add("Synthetic Private", 14, "private", [6])
    add("Synthetic Expired", -1, "government", [5])
    assert [o.id for o in service.list_opportunities(sort="urgent")] == [urgent.id, later.id]
    assert [o.id for o in service.list_opportunities(academic_status="eligible")] == [urgent.id]
    assert [o.id for o in service.list_opportunities(host_type="government")] == [urgent.id]
    assert not eligible(later, Preferences(academic_profile=profile), now)
    assert urgent.academic_requirements.semesters == [5]
    assert urgency_key(urgent, now) < urgency_key(later, now)


LINK = "https://internship.aicte-india.org/internships/1-INTERNSHIP_17969012876b1a89a71a92a"


def test_authenticated_aicte_alert_and_no_host_inference():
    now = datetime.now(UTC)
    deadline = (now + timedelta(days=9)).date().isoformat()
    payload = mail(
        f"Software Engineer Intern\nSynthetic Labs\nBengaluru, India\nSkills: Python, SQL\n"
        f"Stipend: INR 5000/month\nDegree: B.Tech\nApply by: {deadline}\n{LINK}?tracking=private"
    )
    payload["headers"][0]["value"] = "internship@aicte-india.org"
    payload["headers"][1]["value"] = "mx.google.com; dmarc=pass header.from=aicte-india.org"
    (item,) = parse_alert(payload, Preferences(), now)
    assert item.source_key == "aicte-india.org"
    assert item.apply_url == LINK
    assert item.deadline is not None
    assert item.host_type == "unknown"
    assert item.academic_requirements.degrees == ["B.Tech"]
    assert assess(item.academic_requirements, AcademicProfile(degree="B.Tech"))[0] == "needs_review"
    payload["headers"][1]["value"] = "mx.google.com; dmarc=fail header.from=aicte-india.org"
    assert not parse_alert(payload, Preferences(), now)


@pytest.mark.parametrize(
    "link",
    [
        "https://internship.aicte-india.org.evil.test/internships/1-INTERNSHIP_12345678",
        "https://internship.aicte-india.org/login",
        "https://internship.aicte-india.org/internships/codeforgovtech",
        "http://internship.aicte-india.org/internships/1-INTERNSHIP_12345678",
    ],
)
def test_aicte_url_contract_rejects_nonposting_links(link):
    assert job_url(link, "aicte-india.org") is None


def test_aicte_explicit_host_and_old_link():
    from app.communications.job_mail import aicte_metadata

    old = "https://internship.aicte-india.org/internship-details.php?uid=QUJDREVGR0g%3D"
    assert job_url(old + "&utm_source=ignore", "aicte-india.org") == old
    deadline, host, criteria = aicte_metadata(
        ["Host type: Public sector", "Branch: CSE, IT", "Graduation year: 2028"]
    )
    assert deadline is None
    assert host == "public_sector"
    assert criteria.branches == ["CSE", "IT"]
    assert not criteria.complete
