"""No rule reads the survey's answers about Medicaid and CHIP.

PolicyEngine calculates who is on Medicaid and CHIP. A rule that also reads
what a survey respondent said can contradict that: a child who reported
Medicaid was barred from CHIP and enrolled in neither (#15429). Datasets use
the answers to set inputs such as takes_up_medicaid_if_eligible. A rule reads
medicaid_enrolled or chip_enrolled, or receives_medicaid or receives_chip when
somebody tells the model which coverage a person has.

This checks the variable and parameter files as text, so a name in a comment
fails too.
"""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2]
ANSWERS = (
    "has_medicaid_health_coverage_at_interview",
    "has_chip_health_coverage_at_interview",
)


def readers(root):
    files = [*root.glob("variables/**/*.py"), *root.glob("parameters/**/*.yaml")]
    assert files, f"no variable or parameter files under {root}"
    return sorted(
        str(path.relative_to(root))
        for path in files
        if path.stem not in ANSWERS
        and any(answer in path.read_text(encoding="utf-8") for answer in ANSWERS)
    )


def test_no_rule_reads_the_survey_answers():
    assert readers(PACKAGE) == []


def test_a_formula_and_a_list_entry_are_both_caught(tmp_path):
    (tmp_path / "variables").mkdir()
    (tmp_path / "parameters").mkdir()
    (tmp_path / "variables/rule.py").write_text(f'person("{ANSWERS[0]}", period)')
    (tmp_path / "parameters/list.yaml").write_text(f"- {ANSWERS[1]}\n")
    (tmp_path / f"variables/{ANSWERS[0]}.py").write_text(f"class {ANSWERS[0]}: ...")
    assert readers(tmp_path) == ["parameters/list.yaml", "variables/rule.py"]
