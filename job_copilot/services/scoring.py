from __future__ import annotations

from typing import Any

from job_copilot.services.semantic import semantic_similarity


ROLE_FAMILIES = {
    "data_engineering": {
        "keywords": {
            "data engineer",
            "data engineering",
            "etl",
            "elt",
            "data pipeline",
            "data pipelines",
            "warehouse",
            "data warehousing",
            "snowflake",
            "dbt",
            "spark",
            "databricks",
            "fivetran",
            "sql server",
            "migration",
        },
        "bonus": 14,
    },
    "applied_ai": {
        "keywords": {
            "machine learning",
            "ml engineer",
            "machine learning engineer",
            "applied ai",
            "llm",
            "retrieval",
            "rag",
            "search",
            "nlp",
            "recommender",
            "forecasting",
            "genai",
            "generative ai",
        },
        "bonus": 12,
    },
    "data_platform": {
        "keywords": {
            "platform engineer",
            "data platform",
            "governance",
            "lineage",
            "metadata",
            "data quality",
            "snowpark",
            "orchestration",
            "prefect",
            "access control",
        },
        "bonus": 10,
    },
}

DOMAIN_KEYWORDS = {
    "healthcare": {"healthcare", "clinical", "patient", "trial", "biotech", "life sciences"},
    "ai infrastructure": {"ai infrastructure", "llm", "inference", "model serving", "retrieval"},
    "enterprise data platforms": {"enterprise data", "data platform", "warehouse", "governance", "lineage"},
    "fintech": {"fintech", "trading", "payments", "banking", "capital markets"},
    "enterprise saas": {"saas", "b2b", "enterprise software"},
}

NEGATIVE_KEYWORDS = {
    "bi analyst": {"bi analyst", "business intelligence", "power bi", "tableau", "dashboarding"},
    "reporting analyst": {"reporting analyst", "excel", "kpi reporting", "dashboard reporting"},
    "front-end engineer": {"front-end", "frontend", "angular", "react", "ui engineer"},
    "clearance-heavy": {"security clearance", "active clearance", "top secret", "secret clearance", "ts/sci"},
    "consulting-heavy": {"consulting", "consultant", "client-facing consulting"},
    "defense-heavy": {"dod", "department of defense", "government contractor", "federal contract", "defense"},
}

HARD_NEGATIVE_TITLE_TERMS = {
    "immigration",
    "mobility",
    "recruiter",
    "talent",
    "hr",
    "human resources",
    "people operations",
    "intern",
    "internship",
    "support systems architect",
}

OVER_SENIOR_TITLE_TERMS = {"director", "head of", "vp", "vice president", "principal manager", "engineering manager"}

TITLE_EQUIVALENTS = {
    "machine learning engineer": {"ml engineer", "machine learning", "applied ai", "llm engineer"},
    "data engineer": {"data engineer", "data engineering", "etl", "elt", "data platform engineer"},
    "platform engineer": {"platform engineer", "data platform"},
    "analytics engineer": {"analytics engineer"},
    "backend engineer": {"backend engineer", "backend"},
    "applied ai engineer": {"applied ai", "ai engineer", "llm engineer"},
}

SPONSORSHIP_NEGATIVE = {
    "no sponsorship",
    "unable to sponsor",
    "cannot sponsor",
    "must be authorized to work",
    "no visa",
    "no h1b",
    "without sponsorship",
}

SPONSORSHIP_POSITIVE = {
    "visa sponsorship",
    "h-1b",
    "h1b",
    "transfer support",
    "sponsorship available",
    "global hiring",
    "work authorization support",
}

LIKELY_SPONSOR_COMPANIES = {
    "amazon",
    "google",
    "microsoft",
    "meta",
    "oracle",
    "salesforce",
    "adobe",
    "jpmorgan",
    "capital one",
    "snowflake",
    "databricks",
    "servicenow",
    "openai",
    "stripe",
}

LIKELY_UNFRIENDLY_COMPANY_TERMS = {
    "federal",
    "defense",
    "clearance",
    "national security",
    "air force",
    "army",
    "navy",
}


def _job_text(job: dict[str, Any]) -> str:
    fields = [
        str(job.get("title", "")),
        str(job.get("company", "")),
        str(job.get("location", "")),
        str(job.get("work_arrangement", "")),
        str(job.get("description", "")),
        str(job.get("required_skills", "")),
        str(job.get("preferred_skills", "")),
        str(job.get("sponsorship_hints", "")),
    ]
    return " ".join(fields).lower()


def _count_matches(text: str, terms: set[str]) -> list[str]:
    return sorted(term for term in terms if term in text)


def compute_fit_score(job: dict[str, Any], profile: dict[str, Any]) -> tuple[int, str, str]:
    score = 28
    strengths: list[str] = []
    risks: list[str] = []
    text = _job_text(job)

    resume_skills = {skill.lower() for skill in profile.get("skills", [])}
    target_roles = {role.lower() for role in profile.get("target_roles", [])}
    role_priority = [role.lower() for role in profile.get("role_priority", [])]
    preferred_locations = {loc.lower() for loc in profile.get("preferred_locations", [])}
    preferred_work = {item.lower() for item in profile.get("preferred_work_arrangements", [])}
    avoid_roles = {item.lower() for item in profile.get("avoid_roles", [])}
    priority_domains = {item.lower() for item in profile.get("priority_domains", [])}

    skill_matches = _count_matches(text, resume_skills)
    if skill_matches:
        skill_bonus = min(len(skill_matches) * 3, 24)
        score += skill_bonus
        strengths.append(f"Profile skill overlap: {', '.join(skill_matches[:5])}")
    else:
        risks.append("Low overlap with current technical stack.")

    semantic_score, semantic_matches = semantic_similarity(job, profile)
    semantic_bonus = int(round(semantic_score * 0.12))
    score += semantic_bonus
    if semantic_score >= 55:
        if semantic_matches:
            strengths.append(
                f"Semantic profile match: {semantic_score}/100 via {', '.join(semantic_matches[:4])}"
            )
        else:
            strengths.append(f"Semantic profile match: {semantic_score}/100")
    elif semantic_score <= 20:
        risks.append("Semantic similarity to your profile is weak.")

    title = str(job.get("title", "")).lower()
    title_matches = []
    for role in target_roles:
        equivalents = TITLE_EQUIVALENTS.get(role, {role})
        if any(term in title for term in equivalents):
            title_matches.append(role)
    if title_matches:
        score += 14
        strengths.append(f"Title aligns with target role family: {title_matches[0]}")
        for index, preferred_role in enumerate(role_priority):
            equivalents = TITLE_EQUIVALENTS.get(preferred_role, {preferred_role})
            if any(term in title for term in equivalents):
                priority_bonus = max(2, 9 - (index * 2))
                score += priority_bonus
                strengths.append(f"Matches your current role priority: {preferred_role}")
                break
    else:
        score -= 10
        risks.append("Title is outside your core target role families.")

    hard_negative_title_hits = [term for term in HARD_NEGATIVE_TITLE_TERMS if term in title]
    if hard_negative_title_hits:
        score -= 35
        risks.append(f"Title contains hard negative signals: {', '.join(hard_negative_title_hits[:3])}")

    for family_name, family in ROLE_FAMILIES.items():
        matches = _count_matches(text, family["keywords"])
        if matches:
            score += family["bonus"]
            strengths.append(f"{family_name.replace('_', ' ')} signals: {', '.join(matches[:4])}")

    domain_hits: list[str] = []
    for domain in priority_domains:
        keywords = DOMAIN_KEYWORDS.get(domain, {domain})
        if any(keyword in text for keyword in keywords):
            score += 6
            domain_hits.append(domain)
    if domain_hits:
        strengths.append(f"Preferred domain fit: {', '.join(domain_hits[:3])}")

    location = str(job.get("location", "")).lower()
    work_arrangement = str(job.get("work_arrangement", "")).lower()
    if location and any(pref in location for pref in preferred_locations):
        score += 8
        strengths.append("Location matches your stated preferences.")
    elif work_arrangement and any(pref in work_arrangement for pref in preferred_work):
        score += 8
        strengths.append("Work arrangement matches your stated preferences.")
    else:
        risks.append("Location/work arrangement is not clearly aligned.")

    negative_hits: list[str] = []
    for avoid_role in avoid_roles:
        if avoid_role in text:
            negative_hits.append(avoid_role)
    for label, terms in NEGATIVE_KEYWORDS.items():
        if any(term in text for term in terms):
            negative_hits.append(label)
    if negative_hits:
        score -= min(34, 8 + 5 * len(set(negative_hits)))
        risks.append(f"Role leans toward low-priority work: {', '.join(sorted(set(negative_hits))[:4])}")

    negative_sponsorship_hits = _count_matches(text, SPONSORSHIP_NEGATIVE)
    positive_sponsorship_hits = _count_matches(text, SPONSORSHIP_POSITIVE)
    if negative_sponsorship_hits:
        score -= 28
        risks.append("Work authorization language looks unfriendly to sponsorship.")
    elif positive_sponsorship_hits:
        score += 10
        strengths.append("Posting language suggests some sponsorship flexibility.")
    else:
        risks.append("Sponsorship support is not explicit.")

    company = str(job.get("company", "")).lower()
    if company and any(token in company for token in LIKELY_SPONSOR_COMPANIES):
        score += 6
        strengths.append("Employer appears likely to support structured hiring processes.")
        if not negative_sponsorship_hits:
            score += 4
            strengths.append("Employer profile looks more compatible with H-1B transfer risk.")
    elif company and any(token in company for token in LIKELY_UNFRIENDLY_COMPANY_TERMS):
        score -= 10
        risks.append("Employer context looks less compatible with H-1B transfer needs.")

    if "clearance-heavy" in negative_hits:
        score -= 12
        risks.append("Clearance requirement materially reduces practical fit.")

    if "defense-heavy" in negative_hits:
        score -= 10
        risks.append("Defense/government orientation likely reduces sponsorship viability.")

    if "consulting-heavy" in negative_hits and not title_matches:
        score -= 10
        risks.append("Consulting-heavy framing with weak title alignment lowers expected payoff.")

    over_senior_hits = [term for term in OVER_SENIOR_TITLE_TERMS if term in title]
    if over_senior_hits:
        score -= 14
        risks.append("Role may be more senior/managerial than your current target band.")

    salary_text = str(job.get("salary_text", "")).strip()
    if salary_text:
        score += 3
        strengths.append("Compensation is disclosed.")
    else:
        risks.append("Compensation is not disclosed.")

    if not title_matches and not hard_negative_title_hits and score > 82:
        score = 82

    if hard_negative_title_hits and score > 55:
        score = 55

    if over_senior_hits and score > 84:
        score = 84

    if "clearance-heavy" in negative_hits and score > 78:
        score = 72

    if "defense-heavy" in negative_hits and score > 74:
        score = 74

    if "consulting-heavy" in negative_hits and score > 82:
        score = 82

    if "front-end engineer" in negative_hits and score > 84:
        score = 84

    if "bi analyst" in negative_hits and score > 86:
        score = 86

    if semantic_score <= 20 and score > 84:
        score = 84

    risk_count = len(risks)
    if risk_count >= 4 and score > 82:
        score = 82
    elif risk_count == 3 and score > 88:
        score = 88
    elif risk_count == 2 and score > 93:
        score = 93

    score = max(0, min(score, 100))
    fit_summary = " | ".join(strengths) if strengths else "Needs manual review."
    risks_summary = " | ".join(risks) if risks else "No obvious risks from the current heuristic."
    return score, fit_summary, risks_summary
