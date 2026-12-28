"""Local skill relationships. Related work never grants an exact skill match."""

import re

from app.skill_terms import mentions

# Each concept groups tools that support a shared task, not interchangeable credentials.
FAMILIES = (
    ("Neural networks", ("TensorFlow", "PyTorch", "Keras", "JAX", "Deep Learning")),
    ("Predictive modeling", ("Scikit-learn", "XGBoost", "Machine Learning")),
    ("Language models", ("LLM", "Transformers", "Hugging Face", "Generative AI", "NLP")),
    ("Retrieval and agents", ("LangGraph", "LangChain", "LlamaIndex", "RAG")),
    ("Vision", ("Computer Vision", "OpenCV")),
    ("Data analysis", ("Pandas", "NumPy")),
    ("Reporting", ("Power BI", "Tableau")),
    ("Data pipelines", ("ETL", "Airflow", "dbt")),
    ("Distributed processing", ("Spark", "Hadoop")),
    ("Relational databases", ("SQL", "PostgreSQL", "MySQL", "SQLite", "Oracle")),
    ("Python services", ("Django", "Flask", "FastAPI")),
    ("Web interfaces", ("React", "Angular", "Vue.js", "Next.js")),
    ("Cross-platform mobile", ("Flutter", "React Native")),
    ("Cloud platforms", ("Azure", "GCP", "AWS")),
    ("Container infrastructure", ("Docker", "Kubernetes")),
    ("Infrastructure automation", ("Terraform", "Ansible")),
    ("Observability", ("Grafana", "Prometheus")),
    ("Build automation", ("CI/CD", "GitHub Actions", "Jenkins")),
    ("Browser testing", ("Playwright", "Cypress", "Selenium")),
    ("Application security", ("OWASP", "AppSec", "VAPT")),
    ("Embedded development", ("Embedded Systems", "Firmware", "RTOS", "Arduino")),
    ("Digital hardware", ("FPGA", "Verilog")),
    ("Robotics", ("Robotics", "ROS")),
    ("Game development", ("Unity", "Unreal Engine")),
    ("Quantitative strategies", ("Quantitative Research", "Backtesting", "Algorithmic Trading")),
)
VERSION = 1
NEGATIVE = re.compile(
    r"\b(?:no experience|not familiar|never used|learning goals?|plan to learn|want to learn)\b",
    re.I,
)
ACTION = re.compile(
    r"\b(?:built|deployed|developed|trained|implemented|optimized|designed|tested|created|integrated|migrated|automated|evaluated|maintained)\b",
    re.I,
)


def evidence(content, missing):
    relevant = [(label, family) for label, family in FAMILIES if set(family).intersection(missing)]
    if not relevant:
        return []
    # Use bounded sentences so an action in a different project cannot support a skill.
    lines = [
        line
        for line in re.split(r"[\n;]|(?<=[.!?])\s+", content)
        if line.strip() and len(line) <= 640 and not NEGATIVE.search(line)
    ]
    projects = "\n".join(line for line in lines if ACTION.search(line))
    other = "\n".join(lines)
    result = []
    for label, family in relevant:
        for source, project in ((projects, True), (other, False)):
            found = next(
                (skill for skill in family if skill not in missing and mentions(source, skill)),
                None,
            )
            if found:
                result.append(
                    {
                        "area": label,
                        "experience": found,
                        "gap": next(s for s in missing if s in family),
                        "project": project,
                    }
                )
                break
    return sorted(result, key=lambda pair: not pair["project"])
