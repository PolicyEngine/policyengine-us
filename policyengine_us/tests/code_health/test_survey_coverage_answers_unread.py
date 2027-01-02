"""No rule reads the survey's answers about Medicaid and CHIP.

PolicyEngine calculates who is on Medicaid and CHIP. A rule that also reads
what a survey respondent said can contradict that: a child who reported
Medicaid was barred from CHIP and enrolled in neither (#15429). Datasets use
the answers to set inputs such as takes_up_medicaid_if_eligible. A rule reads
medicaid_enrolled or chip_enrolled, or receives_medicaid or receives_chip when
somebody tells the model which coverage a person has.

This checks the variable and parameter files as text, so a name in a comment
fails too. Only the file that defines an answer may name it.
"""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2]
ANSWERS = (
    "has_medicaid_health_coverage_at_interview",
    "has_chip_health_coverage_at_interview",
)
DEFINITIONS = "variables/household/expense/health"


def readers(root):
    files = [*root.glob("variables/**/*.py"), *root.glob("parameters/**/*.yaml")]
    assert files, f"no variable or parameter files under {root}"
    found = set()
    for path in files:
        text, name = path.read_text(encoding="utf-8"), path.relative_to(root).as_posix()
        for answer in ANSWERS:
            if answer in text and name != f"{DEFINITIONS}/{answer}.py":
                found.add(name)
    return sorted(found)


def test_no_rule_reads_the_survey_answers():
    assert readers(PACKAGE) == []


def test_everything_but_a_definition_of_its_own_answer_is_caught(tmp_path):
    medicaid, chip = ANSWERS
    files = {
        "variables/rule.py": f'person("{medicaid}", period)',
        "parameters/list.yaml": f"- {chip}\n",
        f"parameters/{medicaid}.yaml": f"- {medicaid}\n",
        f"{DEFINITIONS}/{medicaid}.py": f"class {medicaid}: ...",
        f"{DEFINITIONS}/{chip}.py": f'class {chip}: person("{medicaid}", period)',
    }
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    assert readers(tmp_path) == sorted(set(files) - {f"{DEFINITIONS}/{medicaid}.py"})
