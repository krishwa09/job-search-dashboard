"""A general-purpose skill vocabulary used to extract skills from free text.

IMPORTANT: this is an extraction dictionary, not a profile. Nothing here is
specific to any one user - it is the vocabulary used to recognise skills in
*any* resume and in *any* job description. The user's actual skills come
entirely from their uploaded resume and their edits.
"""
from __future__ import annotations

import re

# canonical name -> aliases that should map to it
SKILL_ALIASES: dict[str, list[str]] = {
    # languages
    "Java": ["java", "core java", "java 8", "java8", "j2ee"],
    "Python": ["python", "python3", "py3"],
    "JavaScript": ["javascript", "java script", "es6", "ecmascript", "vanilla js"],
    "TypeScript": ["typescript", "ts"],
    "C#": ["c#", "csharp", "c sharp", ".net c#"],
    "C++": ["c++", "cpp"],
    "C": ["c language", "ansi c"],
    "Go": ["golang", "go lang"],
    "Ruby": ["ruby"],
    "PHP": ["php"],
    "Kotlin": ["kotlin"],
    "Swift": ["swift"],
    "Scala": ["scala"],
    "Rust": ["rust"],
    "Shell Scripting": ["bash", "shell scripting", "shell script", "zsh", "powershell"],
    "SQL": ["sql", "t-sql", "pl/sql", "plsql", "ansi sql"],
    "R": ["r language"],
    "Groovy": ["groovy"],
    "Perl": ["perl"],
    "Dart": ["dart"],
    # test automation
    "Selenium": ["selenium", "selenium webdriver", "webdriver", "selenium grid"],
    "Playwright": ["playwright", "playwright java", "playwright python", "@playwright/test"],
    "Cypress": ["cypress", "cypress.io"],
    "Puppeteer": ["puppeteer"],
    "WebdriverIO": ["webdriverio", "wdio"],
    "Appium": ["appium"],
    "TestNG": ["testng", "test ng"],
    "JUnit": ["junit", "junit5", "junit 5"],
    "PyTest": ["pytest", "py.test"],
    "Cucumber": ["cucumber", "gherkin", "specflow"],
    "BDD": ["bdd", "behaviour driven development", "behavior driven development"],
    "TDD": ["tdd", "test driven development"],
    "REST Assured": ["rest assured", "restassured", "rest-assured"],
    "Postman": ["postman", "newman"],
    "SoapUI": ["soapui", "soap ui"],
    "Karate": ["karate framework", "karate dsl"],
    "Robot Framework": ["robot framework"],
    "Jest": ["jest"],
    "Mocha": ["mocha"],
    "Chai": ["chai"],
    "Jasmine": ["jasmine"],
    "Vitest": ["vitest"],
    "Allure": ["allure", "allure report", "allure reports"],
    "Extent Reports": ["extent report", "extent reports", "extentreports"],
    "JMeter": ["jmeter", "apache jmeter"],
    "Gatling": ["gatling"],
    "LoadRunner": ["loadrunner", "load runner"],
    "k6": ["k6", "grafana k6"],
    "Locust": ["locust"],
    "Performance Testing": ["performance testing", "load testing", "stress testing", "soak testing"],
    "API Testing": ["api testing", "api automation", "rest api testing"],
    "UI Automation": ["ui automation", "ui testing", "web automation", "browser automation"],
    "Mobile Testing": ["mobile testing", "android testing", "ios testing", "mobile automation"],
    "Regression Testing": ["regression testing", "regression suite", "regression pack"],
    "Smoke Testing": ["smoke testing", "sanity testing"],
    "Functional Testing": ["functional testing"],
    "Manual Testing": ["manual testing", "manual qa", "exploratory testing"],
    "Integration Testing": ["integration testing"],
    "Unit Testing": ["unit testing", "unit tests"],
    "End-to-End Testing": [
        "end to end testing", "end-to-end testing", "e2e testing", "e2e",
        "end-to-end", "end to end",
    ],
    "Accessibility Testing": ["accessibility testing", "a11y", "wcag"],
    "Security Testing": ["security testing", "penetration testing", "owasp", "vapt"],
    "Contract Testing": ["contract testing", "pact testing", "consumer driven contract"],
    "JSON Schema Validation": ["json schema validation", "json schema"],
    "Test Planning": ["test planning", "test strategy", "test plan"],
    "Test Case Design": ["test case design", "test case authoring", "test design"],
    "Defect Triage": ["defect triage", "bug triage", "defect management"],
    "Playwright Component Testing": ["component testing"],
    "Visual Regression Testing": ["visual regression", "percy", "applitools"],
    # frontend
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs"],
    "Angular": ["angular", "angularjs", "angular 2+"],
    "Vue.js": ["vue", "vue.js", "vuejs", "nuxt"],
    "Svelte": ["svelte", "sveltekit"],
    "Redux": ["redux", "redux toolkit"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3", "sass", "scss", "less"],
    "Tailwind CSS": ["tailwind", "tailwind css", "tailwindcss"],
    "Bootstrap": ["bootstrap"],
    "Material UI": ["material ui", "mui"],
    "Webpack": ["webpack"],
    "Vite": ["vite"],
    # backend / frameworks
    "Spring Boot": ["spring boot", "springboot"],
    "Spring": ["spring framework", "spring mvc", "spring security"],
    "Hibernate": ["hibernate", "jpa"],
    "Node.js": ["node", "node.js", "nodejs"],
    "Express": ["express", "express.js", "expressjs"],
    "FastAPI": ["fastapi", "fast api"],
    "Django": ["django"],
    "Flask": ["flask"],
    ".NET": [".net", "dotnet", "asp.net", "asp.net core"],
    "Rails": ["ruby on rails", "rails"],
    "Laravel": ["laravel"],
    "GraphQL": ["graphql", "apollo"],
    "gRPC": ["grpc"],
    "REST APIs": ["rest api", "restful api", "rest apis", "restful"],
    "Microservices": ["microservices", "micro services", "microservice architecture"],
    "Kafka": ["kafka", "apache kafka"],
    "RabbitMQ": ["rabbitmq", "rabbit mq"],
    "Celery": ["celery"],
    # data
    "MySQL": ["mysql", "mariadb"],
    "PostgreSQL": ["postgres", "postgresql", "psql"],
    "MongoDB": ["mongodb", "mongo"],
    "Oracle": ["oracle db", "oracle database", "oracle sql"],
    "SQL Server": ["sql server", "mssql", "microsoft sql server"],
    "Redis": ["redis"],
    "Elasticsearch": ["elasticsearch", "elastic search", "opensearch"],
    "Snowflake": ["snowflake"],
    "BigQuery": ["bigquery", "big query"],
    "Databricks": ["databricks"],
    "Spark": ["spark", "apache spark", "pyspark"],
    "Hadoop": ["hadoop"],
    "Airflow": ["airflow", "apache airflow"],
    "dbt": ["dbt"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "ETL": ["etl", "elt", "data pipeline"],
    "Data Modeling": ["data modeling", "data modelling", "dimensional modeling"],
    "JSON": ["json"],
    "XML": ["xml", "xsd", "xpath"],
    "YAML": ["yaml", "yml"],
    # cloud / devops
    "AWS": ["aws", "amazon web services", "ec2", "s3", "lambda", "cloudformation"],
    "Azure": ["azure", "microsoft azure", "azure devops"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Docker": ["docker", "dockerised", "dockerized", "containerisation", "containerization"],
    "Kubernetes": ["kubernetes", "k8s", "eks", "aks", "gke"],
    "Jenkins": ["jenkins", "jenkinsfile"],
    "GitHub Actions": ["github actions", "gh actions"],
    "GitLab CI": ["gitlab ci", "gitlab-ci", "gitlab pipelines"],
    "CircleCI": ["circleci", "circle ci"],
    "Travis CI": ["travis ci"],
    "Bamboo": ["bamboo"],
    "TeamCity": ["teamcity"],
    "CI/CD": ["ci/cd", "ci cd", "continuous integration", "continuous delivery", "continuous deployment"],
    "Terraform": ["terraform"],
    "Ansible": ["ansible"],
    "Maven": ["maven", "apache maven", "pom.xml"],
    "Gradle": ["gradle"],
    "npm": ["npm", "yarn", "pnpm"],
    "Git": ["git", "version control"],
    "GitHub": ["github"],
    "GitLab": ["gitlab"],
    "Bitbucket": ["bitbucket"],
    "Linux": ["linux", "unix", "ubuntu", "centos"],
    "Nginx": ["nginx"],
    "Grafana": ["grafana"],
    "Prometheus": ["prometheus"],
    "Datadog": ["datadog"],
    "Splunk": ["splunk"],
    "ELK Stack": ["elk stack", "elk", "logstash", "kibana"],
    "New Relic": ["new relic", "newrelic"],
    "Sentry": ["sentry"],
    # auth / security
    "OAuth2": ["oauth", "oauth2", "oauth 2.0"],
    "JWT": ["jwt", "json web token"],
    "SAML": ["saml"],
    "SSO": ["sso", "single sign on"],
    # process / tools
    "Agile": ["agile", "agile methodology"],
    "Scrum": ["scrum", "sprint planning", "daily standup"],
    "Kanban": ["kanban"],
    "JIRA": ["jira", "atlassian jira"],
    "Confluence": ["confluence"],
    "TestRail": ["testrail", "test rail"],
    "Zephyr": ["zephyr", "zephyr scale"],
    "qTest": ["qtest"],
    "Azure Test Plans": ["azure test plans", "mtm"],
    "Xray": ["xray test management"],
    "Slack": ["slack"],
    "Figma": ["figma"],
    # cs fundamentals / ai
    "Object-Oriented Programming": ["oops", "oop", "object oriented programming", "object-oriented programming"],
    "Data Structures": ["data structures", "dsa", "data structures and algorithms"],
    "Algorithms": ["algorithms"],
    "DBMS": ["dbms", "database management"],
    "Operating Systems": ["operating systems"],
    "Computer Networks": ["computer networks", "networking"],
    "System Design": ["system design", "high level design", "low level design"],
    "Design Patterns": ["design patterns", "page object model", "pom design"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning", "neural networks"],
    "NLP": ["nlp", "natural language processing"],
    "LLM": ["llm", "large language model", "prompt engineering", "genai", "generative ai"],
    "OpenAI API": ["openai api", "chatgpt api", "gpt-4"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "scikit-learn": ["scikit-learn", "sklearn"],
}

# Skills that frequently imply one another, used to award partial credit.
RELATED_SKILLS: dict[str, set[str]] = {
    "Selenium": {"Playwright", "Cypress", "WebdriverIO", "Puppeteer"},
    "Playwright": {"Selenium", "Cypress", "Puppeteer", "WebdriverIO"},
    "Cypress": {"Playwright", "Selenium", "WebdriverIO"},
    "TestNG": {"JUnit", "PyTest"},
    "JUnit": {"TestNG", "PyTest"},
    "PyTest": {"JUnit", "TestNG"},
    "REST Assured": {"Postman", "API Testing", "Karate"},
    "Postman": {"REST Assured", "API Testing"},
    "JMeter": {"Gatling", "k6", "Locust", "Performance Testing"},
    "Jenkins": {"GitHub Actions", "GitLab CI", "CI/CD", "CircleCI"},
    "GitHub Actions": {"Jenkins", "GitLab CI", "CI/CD"},
    "MySQL": {"PostgreSQL", "SQL", "Oracle", "SQL Server"},
    "PostgreSQL": {"MySQL", "SQL", "Oracle"},
    "Java": {"Kotlin", "Scala"},
    "JavaScript": {"TypeScript", "Node.js"},
    "TypeScript": {"JavaScript"},
    "React": {"Next.js", "Redux", "Vue.js", "Angular"},
    "AWS": {"Azure", "GCP"},
    "Azure": {"AWS", "GCP"},
    "GCP": {"AWS", "Azure"},
    "Docker": {"Kubernetes"},
    "Kubernetes": {"Docker"},
    "Maven": {"Gradle"},
    "Gradle": {"Maven"},
    "Spring Boot": {"Spring", "Hibernate", "Java"},
}

# Role families, used for title/role compatibility rather than exact matching.
ROLE_FAMILIES: dict[str, list[str]] = {
    "sdet": [
        "sdet", "software development engineer in test", "software engineer in test",
        "test automation engineer", "automation test engineer", "qa automation engineer",
        "automation engineer", "qa engineer", "quality engineer", "test engineer",
        "software test engineer", "quality assurance engineer", "qa analyst",
        "automation qa", "senior qa", "qa lead", "test lead", "quality assurance",
        "performance test engineer", "mobile test engineer", "api test engineer",
    ],
    "backend": [
        "backend developer", "backend engineer", "back end developer", "java developer",
        "python developer", "node developer", "api developer", "software engineer backend",
        "golang developer", "server side developer", ".net developer", "php developer",
    ],
    "frontend": [
        "frontend developer", "frontend engineer", "front end developer", "react developer",
        "angular developer", "ui developer", "web developer", "javascript developer",
    ],
    "fullstack": [
        "full stack developer", "fullstack developer", "full stack engineer", "mern developer",
        "mean developer", "full-stack engineer",
    ],
    "software": [
        "software engineer", "software developer", "sde", "member of technical staff",
        "application developer", "programmer analyst", "senior software engineer",
    ],
    "devops": [
        "devops engineer", "site reliability engineer", "sre", "platform engineer",
        "build and release engineer", "cloud engineer", "infrastructure engineer",
        "devsecops", "release engineer",
    ],
    "data": [
        "data engineer", "data analyst", "analytics engineer", "bi developer",
        "business intelligence", "etl developer", "data scientist", "machine learning engineer",
        "ml engineer", "ai engineer",
    ],
    "mobile": [
        "android developer", "ios developer", "mobile developer", "flutter developer",
        "react native developer",
    ],
    "product": [
        "product manager", "product owner", "business analyst", "technical program manager",
        "project manager", "scrum master",
    ],
    "support": [
        "support engineer", "technical support", "production support", "application support",
    ],
    "security": [
        "security engineer", "application security", "penetration tester", "security analyst",
    ],
}

_LOOKUP: dict[str, str] = {}
for _canon, _aliases in SKILL_ALIASES.items():
    _LOOKUP[_canon.lower()] = _canon
    for _a in _aliases:
        _LOOKUP[_a.lower()] = _canon

# Longest first so "rest assured" wins over "rest"
_SORTED_TERMS = sorted(_LOOKUP.keys(), key=len, reverse=True)
_PATTERNS = [
    (term, re.compile(r"(?<![a-zA-Z0-9+#.])" + re.escape(term) + r"(?![a-zA-Z0-9+#])", re.I))
    for term in _SORTED_TERMS
]

ALL_CANONICAL = sorted(SKILL_ALIASES.keys())


def canonicalize(term: str) -> str:
    """Map a free-text skill to its canonical name (or title-case it)."""
    cleaned = re.sub(r"\s*\([^)]*\)", "", term)           # "Cucumber (BDD)" -> "Cucumber"
    cleaned = cleaned.strip().strip(".,;:()[]").strip()
    if not cleaned:
        return ""
    hit = _LOOKUP.get(cleaned.lower())
    if hit:
        return hit
    if cleaned.isupper() and len(cleaned) <= 6:
        return cleaned
    return cleaned[:60]


def extract_skills(text: str, limit: int = 80) -> list[str]:
    """Find every known skill mentioned in the text, in order of appearance."""
    if not text:
        return []
    found: dict[str, int] = {}
    lowered = text.lower()
    for term, pattern in _PATTERNS:
        if term not in lowered:
            continue
        m = pattern.search(text)
        if m:
            canon = _LOOKUP[term]
            found.setdefault(canon, m.start())
    ordered = sorted(found.items(), key=lambda kv: kv[1])
    return [k for k, _ in ordered][:limit]


def related(skill: str) -> set[str]:
    return RELATED_SKILLS.get(skill, set())


def role_family(title: str) -> str | None:
    """Classify a job title into a role family."""
    if not title:
        return None
    t = re.sub(r"[^a-z0-9 ]+", " ", title.lower())
    t = re.sub(r"\s+", " ", t).strip()
    best: tuple[str, int] | None = None
    for family, titles in ROLE_FAMILIES.items():
        for candidate in titles:
            if candidate in t:
                score = len(candidate)
                if best is None or score > best[1]:
                    best = (family, score)
    return best[0] if best else None


def role_families(titles: list[str]) -> set[str]:
    out = set()
    for t in titles or []:
        fam = role_family(t)
        if fam:
            out.add(fam)
    return out
