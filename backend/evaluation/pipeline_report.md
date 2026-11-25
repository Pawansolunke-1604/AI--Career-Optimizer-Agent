# Stage 2: messy files through the full pipeline

5 files: 5 pass, 0 warn, 0 fail

| File | Result | Skill recall | Precision | Score | Notes |
|---|---|---|---|---|---|
| two-column PDF | PASS | 100% | 100% | 91 | - |
| Canva-style, normal headings | PASS | 100% | 100% | 79 | - |
| Canva-style, unusual headings | PASS | 100% | 88% | 79 | - |
| 3-page long resume | PASS | 100% | 100% | 87 | - |
| Word with a 2-column table | PASS | 100% | 100% | 65 | - |

## Details

### two-column PDF
Skills found: Java, Spring Boot, MySQL, REST APIs, Git, Docker, Maven, JUnit
Matched required: Java, Spring Boot, REST APIs, SQL, Git | missing required: -
Years: 0.5 | Score: 91 (Strong match)

### Canva-style, normal headings
Skills found: Python, FastAPI, PostgreSQL, Docker, Git, Redis, Linux
Matched required: Python, FastAPI, SQL, Docker | missing required: -
Years: 0.0 | Score: 79 (Good match)

### Canva-style, unusual headings
Skills found: Python, FastAPI, PostgreSQL, Docker, Git, Redis, Linux, APIs
Matched required: Python, FastAPI, SQL, Docker | missing required: -
Years: 2.1 | Score: 79 (Good match)

### 3-page long resume
Skills found: Java, Spring Boot, React, JavaScript, MySQL, Git, Docker, REST APIs, Maven
Matched required: Java, Spring Boot, REST APIs, SQL, Git | missing required: -
Years: 12.0 | Score: 87 (Strong match)

### Word with a 2-column table
Skills found: Python, Pandas, NumPy, scikit-learn, SQL
Matched required: Python, Pandas, NumPy, scikit-learn, SQL | missing required: -
Years: 0.5 | Score: 65 (Good match)

Answer keys were written by hand from the files we generated, so this set is small and synthetic. A WARN on 'unusual headings' is expected sometimes: it shows where the extractor struggles.
