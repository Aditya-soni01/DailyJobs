"""Who each digest is for. Edit these term lists to retune relevance.

A job must contain at least one `role_core` term (in title, tags or
description) to be considered at all, plus every `required_terms` entry.
That gate is what keeps generic "Software Engineer" roles from flooding the
QA digest. Each profile has its own seen-history file and recipient.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    name: str                    # used in logs, e.g. "QA/SDET"
    role_core: tuple
    skills_high: tuple
    skills_med: tuple
    nice_to_have: tuple
    negative: tuple
    top_n: int                   # how many jobs go into the email
    seen_file: str
    digest_file: str             # HTML copy of the last digest (uploaded as an artifact)
    heading: str
    subject: str                 # str.format() template with {count} and {date}
    empty_html: str              # body sent when nothing new matched
    gemini_persona: str          # first line of the Gemini re-rank prompt
    gemini_label: str            # log label for the Gemini step
    required_terms: tuple = ()
    mail_to_env: str = ""        # env var holding the recipient(s); "" = use MAIL_TO
    mail_to_default: str = ""    # fallback when mail_to_env is unset


QA_SDET = Profile(
    name="QA/SDET",
    role_core=(
        "qa", "quality assurance", "quality engineer", "sdet", "tester",
        "test engineer", "test automation", "automation engineer",
        "software engineer in test", "software development engineer in test",
        "test analyst", "qa engineer", "qa automation",
    ),
    skills_high=(
        "python", "pytest", "selenium", "robot framework", "playwright",
        "cypress", "api testing", "rest api", "api automation", "postman",
        "appium", "requests", "restassured", "rest assured", "rest-assured",
    ),
    skills_med=(
        "ci/cd", "jenkins", "github actions", "sql", "jira", "agile", "scrum",
        "automation framework", "regression", "docker", "kubernetes", "git",
        "json", "android", "adb",
    ),
    nice_to_have=(
        "genai", "generative ai", "llm", "ai", "performance testing",
        "jmeter", "load testing", "burp suite", "security testing",
    ),
    negative=(
        "unpaid", "internship", "intern ", "commission only", "no remote",
        "onsite only", "manual only", "entry level", "junior",  # candidate is senior (9 yrs)
    ),
    top_n=35,
    seen_file="seen.json",
    digest_file="digest.html",
    heading="Remote QA / SDET jobs",
    subject="[Jobs] {count} remote QA/SDET roles — {date:%d %b}",
    empty_html="<p>No new QA/SDET remote roles matched today. The pipeline ran fine.</p>",
    gemini_persona=(
        "You are screening remote jobs for a Senior SDET / QA Automation Engineer "
        "with 9 years of experience in Python, Pytest, Selenium, Robot Framework, "
        "REST API testing, CI/CD (Jenkins), SQL and some GenAI tooling.\n"
    ),
    gemini_label="gemini",
)


PYTHON_DEV = Profile(
    name="Python Developer",
    role_core=(
        "python developer", "python engineer", "python programmer",
        "senior python", "backend developer", "backend engineer",
        "software engineer", "software developer", "fullstack", "full stack",
        "full-stack", "api developer", "data engineer", "platform engineer",
    ),
    required_terms=("python",),
    skills_high=(
        "python", "fastapi", "django", "flask", "rest api", "api development",
        "sql", "postgresql", "mysql", "oop", "object oriented", "pytest",
        "requests", "api integration", "json", "modular framework",
    ),
    skills_med=(
        "ci/cd", "jenkins", "github actions", "docker", "kubernetes", "git",
        "aws", "gcp", "azure", "agile", "scrum", "microservices", "celery",
        "redis", "rabbitmq", "kafka", "linux", "bash",
    ),
    nice_to_have=(
        "genai", "generative ai", "llm", "langchain", "openai", "claude",
        "copilot", "ml", "machine learning", "data pipeline", "ocr",
        "computer vision", "confluence", "adb", "android",
    ),
    negative=(
        "unpaid", "internship", "intern ", "commission only", "no remote",
        "onsite only", "entry level", "junior", "fresher",
    ),
    top_n=25,
    seen_file="seen_python.json",
    digest_file="digest_python.html",
    heading="Remote Python Developer jobs (India-eligible)",
    subject="[Python Jobs] {count} remote roles — {date:%d %b}",
    empty_html="<p>No new remote Python Developer roles matched today. Pipeline ran fine.</p>",
    gemini_persona=(
        "You are screening remote jobs for a Senior Python Developer with 9 years of "
        "experience in Python, OOP, REST API development (FastAPI/Django/Flask), SQL, "
        "CI/CD (Jenkins), modular framework design, GenAI tooling (Claude, Copilot), "
        "and system/log data processing. Candidate is based in India.\n"
    ),
    gemini_label="gemini-python",
    mail_to_env="PYTHON_MAIL_TO",
    mail_to_default="ashwarysoni17@gmail.com",
)

# Order matters only for logs and email order: QA runs first, as before.
PROFILES = (QA_SDET, PYTHON_DEV)
