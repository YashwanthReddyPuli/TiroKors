"""Each individual discovery choice must work in both saved searches and the inbox."""

import pytest

from app.discovery import screen
from app.discovery.catalog import ALL_ROLES, FAMILIES, categories_for
from app.discovery.quality.internship import evaluate_internship_eligibility
from app.discovery.schemas import ManualImportPayload
from app.discovery.service import DiscoveryService

TITLES = {
    "MERN / MEAN Stack": "MERN Stack Developer|MEAN Stack Developer",
    "Full Stack": "Full-Stack Developer|Fullstack Engineer",
    "Frontend / UI Engineer": "Front-end Developer|UI Engineer",
    "Backend": "Backend Developer|Back End Engineer",
    "Web / React / Angular / Next.js": "Web Developer|React Developer|Angular Developer|Next.js Developer",
    "Python / Django / FastAPI": "Python Developer|Django Developer|FastAPI Developer",
    "Java / Spring Boot": "Java Developer|Spring Boot Developer",
    "Node.js": "Node.js Developer|NodeJS Engineer",
    ".NET / C#": ".NET Developer|C# Developer",
    "PHP / Laravel": "PHP Developer|Laravel Developer",
    "WordPress / Shopify": "WordPress Developer|Shopify Developer",
    "Software Development Engineer (SDE)": "Software Development Engineer|SDE",
    "Software Engineer (SWE)": "Software Engineer|SWE",
    "Software Development": "Software Developer",
    "Android / Kotlin": "Android Developer|Kotlin Developer",
    "iOS / Swift": "iOS Developer|Swift Developer",
    "Flutter": "Flutter Developer",
    "React Native": "React Native Developer",
    "Mobile App Development": "Mobile App Developer",
    "AI / ML Research": "AI Research|ML Research|AI / ML Research",
    "Artificial Intelligence": "Artificial Intelligence|AI",
    "Machine Learning": "Machine Learning|ML",
    "Agentic AI": "Agentic AI",
    "Generative AI": "Generative AI|LLM Engineer",
    "Computer Vision": "Computer Vision",
    "NLP": "NLP|Natural Language Processing",
    "Deep Learning": "Deep Learning",
    "MLOps": "MLOps",
    "Data Science": "Data Science|Data Scientist",
    "Data Analytics": "Data Analyst|Data Analytics",
    "Business / Product Analyst": "Business Analyst|Product Analyst",
    "Data Engineering": "Data Engineer",
    "Big Data / ETL": "Big Data|ETL",
    "Databases": "Database Administrator",
    "Cloud Engineering": "Cloud Engineer|AWS Engineer|Azure Engineer|GCP Engineer",
    "DevOps": "DevOps Engineer",
    "Site Reliability (SRE)": "Site Reliability Engineer|SRE",
    "Platform Engineering": "Platform Engineer",
    "Linux / Systems Administration": "Linux Administrator|Systems Administrator",
    "Network Engineering": "Network Engineer",
    "Cybersecurity": "Cybersecurity|Cyber Security",
    "Information Security": "Information Security|InfoSec",
    "Ethical Hacking / VAPT": "Ethical Hacking|VAPT|Vulnerability Assessment & Penetration Testing",
    "SOC Analyst": "SOC Analyst|Security Operations Center Analyst",
    "Application Security": "Application Security|AppSec",
    "SDET": "Software Development Engineer in Test|SDET",
    "Automation Testing": "Automation Testing",
    "Manual Testing": "Manual Testing",
    "Quality Assurance": "Quality Assurance|QA",
    "Embedded Systems": "Embedded Systems",
    "Firmware": "Firmware Engineer",
    "IoT": "IoT|Internet of Things",
    "Robotics": "Robotics Software",
    "C / C++ Systems": "C Systems Developer|C++ Systems Developer",
    "Hardware & VLSI": "VLSI Design",
    "Blockchain / Web3": "Blockchain|Web3 Developer",
    "Smart Contracts": "Smart Contract Developer",
    "Game Development": "Game Developer|Unity Developer|Unreal Developer",
    "AR / VR": "AR Developer|VR Developer|Augmented Reality Developer|Virtual Reality Developer",
    "CS Research": "Computer Science Research",
    "Product Management (TPM / PM)": "Technical Product Management|TPM|Product Management|PM",
    "UI/UX Design": "UI/UX Design|UI Designer|UX Designer",
    "Technical Writing / Documentation": "Technical Writer|Documentation",
    "Developer Relations": "Developer Relations|DevRel|Developer Advocate",
    "Solutions / Pre-Sales Engineering": "Solutions Engineer|Pre-Sales Engineer",
    "Technical / Application Support": "Technical Support|Application Support Engineer",
    "ERP / SAP / Salesforce": "ERP Developer|SAP Developer|Salesforce Developer",
    "RPA": "RPA|Robotic Process Automation",
    "Quant Research": "Quantitative Researcher|Quant Research",
    "Quant Development": "Quantitative Developer|Quant Developer",
    "Quant Trading": "Algorithmic Trading|Quant Trader",
    "Quantitative Finance": "Quantitative Analyst|Quant Finance",
}


def test_catalog_examples_are_complete():
    assert TITLES.keys() == ALL_ROLES.keys()


@pytest.mark.parametrize("name", TITLES)
def test_role_and_family(name):
    family = next(k for k, v in FAMILIES.items() if name in v)
    for example in TITLES[name].split("|"):
        service = DiscoveryService(use_db=False, catalog=[])
        title = example + " Intern"
        assert evaluate_internship_eligibility(title).is_internship
        item = service.import_manual(
            ManualImportPayload(
                title=title,
                company="Synthetic Lab",
                location="Bangalore, India",
                work_mode="remote",
            )
        )
        assert screen.role(item, categories_for([name]), []) == name, title
        assert service.list_opportunities(role=name, work_mode="remote") == [item]
        assert service.list_opportunities(role="group:" + family) == [item]
        assert service.list_opportunities(role=name, work_mode="hybrid") == []


@pytest.mark.parametrize(
    "title,role",
    [
        ("JavaScript Developer Intern", "Java / Spring Boot"),
        ("Software Development Engineer in Test Intern", "Software Development Engineer (SDE)"),
        ("React Native Developer Intern", "Web / React / Angular / Next.js"),
        ("Product Management Intern", "Machine Learning"),
        ("Sales Intern", "Quantitative Finance"),
    ],
)
def test_similar_titles_are_distinct(title, role):
    service = DiscoveryService(use_db=False, catalog=[])
    service.import_manual(
        ManualImportPayload(title=title, company="Synthetic Lab", location="Pune, India")
    )
    assert service.list_opportunities(role=role) == []


def test_cs_only_filters_existing_inbox_without_deleting_other_roles():
    service = DiscoveryService(use_db=False, catalog=[])
    for title in ("Product Management Intern", "DevOps Intern", "Quant Trading Intern"):
        service.import_manual(
            ManualImportPayload(title=title, company="Synthetic Lab", location="Pune, India")
        )
    assert [item.title for item in service.list_opportunities(role="group:CS only")] == [
        "DevOps Intern"
    ]
    assert len(service.list_opportunities()) == 3
