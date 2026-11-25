"""Stage 2: messy files through the WHOLE pipeline with real Gemini.

Run from the backend folder:
    python -m evaluation.run_pipeline_eval
About 8 Gemini calls (5 resumes + 3 job descriptions), roughly 1-2 minutes. No report calls.
Result is printed and saved to evaluation/pipeline_report.md.

Flow per file: build messy file -> read text (same code path as an upload) -> guardrails ->
Gemini extracts skills -> Python scores -> compare with the answers we wrote down by hand.
"""
import argparse
import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.agents.tools.jd_parser_tool import extract_jd_data
from app.agents.tools.resume_parser_tool import extract_resume_data
from app.main import app
from app.services import guardrails
from app.services.scoring_service import compute_match
from app.utils.skill_normalizer import is_grounded, normalize_skills
from evaluation.cases import JDS
from evaluation.run_file_checks import (DOCX, PDF, PARSE_URL, design_pdf, docx_resume, long_resume_pdf,
                                        squash, two_column_pdf)

REPORT_PATH = Path(__file__).parent / "pipeline_report.md"

KARAN_JD = """Job Title: Junior Backend Developer
Company: Skyline Labs
We are hiring a Junior Backend Developer to build and maintain APIs for our products.
Responsibilities: develop REST services, write database queries, deploy services in containers.
Requirements: Python, FastAPI, PostgreSQL, Docker. 0-3 years of experience.
Preferred skills: Redis, Kubernetes.
Qualification: Degree in Computer Science or a related field.
"""
JD_TEXTS = {"java_jd": JDS["java_jd"]["text"], "ml_jd": JDS["ml_jd"]["text"], "karan_jd": KARAN_JD}

# name, filename, mime, file bytes, jd key, skills that ARE on the resume (our answer key),
# skills that must NOT be reported as missing, min score, max score, soft?
CASES = [
    ("two-column PDF", "two_col.pdf", PDF, two_column_pdf(), "java_jd",
     ["Java", "Spring Boot", "MySQL", "REST APIs", "Git", "Docker", "Maven", "JUnit"],
     ["Java", "Spring Boot", "REST APIs", "Git", "Docker", "JUnit"], 70, 100, False),
    ("Canva-style, normal headings", "canva.pdf", PDF,
     design_pdf({"about": "Profile", "tools": "Skills", "work": "Experience", "school": "Education"}), "karan_jd",
     ["Python", "FastAPI", "PostgreSQL", "Docker", "Git", "Redis", "Linux"],
     ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"], 70, 100, False),
    ("Canva-style, unusual headings", "canva2.pdf", PDF,
     design_pdf({"about": "Hello there", "tools": "My toolbox", "work": "Where I've worked", "school": "Where I studied"}),
     "karan_jd", ["Python", "FastAPI", "PostgreSQL", "Docker", "Git", "Redis", "Linux"],
     ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"], 70, 100, True),
    ("3-page long resume", "long.pdf", PDF, long_resume_pdf(), "java_jd",
     ["Java", "Spring Boot", "React", "JavaScript", "MySQL", "Git", "Docker", "REST APIs", "Maven"],
     ["Java", "Spring Boot", "REST APIs", "Git", "Docker"], 70, 100, False),
    ("Word with a 2-column table", "table.docx", DOCX, docx_resume(True), "ml_jd",
     ["Python", "Pandas", "NumPy", "scikit-learn", "SQL"],
     ["Python", "Pandas", "NumPy", "scikit-learn", "SQL"], 65, 100, False),
]


def keys(skills):
    return set(normalize_skills(skills))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pause", type=float, default=4, help="seconds to wait between Gemini calls")
    args = parser.parse_args()

    client = TestClient(app)
    jds: dict[str, object] = {}
    rows, details, totals = [], [], {"PASS": 0, "FAIL": 0, "WARN": 0}

    for name, filename, mime, data, jd_key, answer, not_missing, lo, hi, soft in CASES:
        problems, notes = [], []
        # 1. read the file like a real upload
        resp = client.post(PARSE_URL, files={"file": (filename, data, mime)})
        text = resp.json().get("preview", "") if resp.status_code == 200 else ""
        if resp.status_code != 200 or not text:
            problems.append(f"file could not be read (status {resp.status_code})")
            totals["FAIL"] += 1
            rows.append([name, "FAIL", "-", "-", "-", "; ".join(problems)])
            continue
        # 2. guardrails
        try:
            guardrails.validate_resume_text(text)
            text, removed = guardrails.sanitize_document(text, "resume")
        except Exception as exc:  # InputRejectedError
            problems.append("guardrails rejected the resume: " + getattr(exc, "message", str(exc)))
            totals["FAIL"] += 1
            rows.append([name, "FAIL", "-", "-", "-", "; ".join(problems)])
            continue
        # 3. Gemini extraction (job description is cached, same JD is only read once)
        time.sleep(args.pause)
        resume = extract_resume_data(text)
        if jd_key not in jds:
            time.sleep(args.pause)
            jds[jd_key] = extract_jd_data(guardrails.sanitize_document(JD_TEXTS[jd_key], "jd")[0])
        match = compute_match(resume, jds[jd_key], text)

        # 4. compare with the answer key
        exp, got = keys(answer), keys(resume.skills)
        recall = len(exp & got) / len(exp)
        precision = len(exp & got) / len(got) if got else 0.0
        invented = [s for s in resume.skills if not is_grounded(s, text.lower())]
        all_missing = match.required.missing + match.preferred.missing + match.keywords.missing
        false_gaps = [s for s in all_missing if keys([s]) & keys(not_missing)]
        score = match.overall_score

        if recall < 0.85:
            problems.append(f"missed skills: {', '.join(sorted(exp - got))}")
        if invented:
            problems.append(f"invented skills: {', '.join(invented)}")
        if false_gaps:
            problems.append(f"false gaps: {', '.join(false_gaps)}")
        if not lo <= score <= hi:
            problems.append(f"score {score} outside {lo}-{hi}")
        if precision < 0.8:
            notes.append(f"extra skills (not in answer key, check by eye): {', '.join(sorted(got - exp))}")
        if name.startswith("3-page") and match.candidate_experience_years < 8:
            problems.append(f"experience years too low ({match.candidate_experience_years})")

        verdict = "PASS" if not problems else ("WARN" if soft else "FAIL")
        totals[verdict] += 1
        rows.append([name, verdict, f"{recall:.0%}", f"{precision:.0%}", str(score), "; ".join(problems + notes) or "-"])
        details.append(f"### {name}\nSkills found: {', '.join(resume.skills)}\n"
                       f"Matched required: {', '.join(match.required.matched) or '-'} | missing required: "
                       f"{', '.join(match.required.missing) or '-'}\n"
                       f"Years: {match.candidate_experience_years} | Score: {score} ({match.label})\n")

    lines = ["# Stage 2: messy files through the full pipeline", "",
             f"{len(CASES)} files: {totals['PASS']} pass, {totals['WARN']} warn, {totals['FAIL']} fail", "",
             "| File | Result | Skill recall | Precision | Score | Notes |", "|---|---|---|---|---|---|"]
    lines += ["| " + " | ".join(c.replace("|", "/") for c in r) + " |" for r in rows]
    lines += ["", "## Details", ""] + details
    lines += ["Answer keys were written by hand from the files we generated, so this set is small and synthetic. "
              "A WARN on 'unusual headings' is expected sometimes: it shows where the extractor struggles."]
    out = "\n".join(lines)
    REPORT_PATH.write_text(out + "\n", encoding="utf-8")
    print(out)
    print(f"\nSaved to {REPORT_PATH}")


if __name__ == "__main__":
    main()