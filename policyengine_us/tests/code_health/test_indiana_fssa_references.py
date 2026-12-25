import ast
from pathlib import Path

import pytest
import yaml


PACKAGE = Path(__file__).resolve().parents[2]
FSSA = Path("gov/states/in/fssa")
MANUALS = "https://www.in.gov/fssa/carefinder/files/CCDF-"


@pytest.mark.parametrize(
    "variable, locator",
    [
        ("in_ccdf_age_group", MANUALS + "Provider-Manual.pdf#page=15"),
        ("in_ccdf_eligible_child", MANUALS + "Policy-Manual.pdf#page=11"),
        ("in_ccdf_asset_eligible", MANUALS + "Policy-Manual.pdf#page=35"),
        ("in_ccdf_gross_income", MANUALS + "Policy-Manual.pdf#page=29"),
        ("in_ccdf_countable_income", MANUALS + "Policy-Manual.pdf#page=29"),
        ("in_ccdf_max_rate_per_child", MANUALS + "Policy-Manual.pdf#page=41"),
        ("in_ssp_rcap", "https://iar.iga.in.gov/code/2026/455/1#455-1-3-3"),
        (
            "in_ssp_rcap_eligible",
            "https://iga.in.gov/laws/2025/ic/titles/12/#12-10-6-2.1",
        ),
    ],
    ids=[
        "age-group",
        "child-eligibility",
        "asset-eligibility",
        "gross-income",
        "countable-income",
        "maximum-rate",
        "rcap-payment",
        "rcap-eligibility",
    ],
)
def test_variable_reference(variable, locator):
    path = next((PACKAGE / "variables" / FSSA).rglob(f"{variable}.py"))
    reference = next(
        ast.literal_eval(node.value)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Assign)
        and getattr(node.targets[0], "id", None) == "reference"
    )
    if isinstance(reference, str):
        reference = (reference,)
    assert locator in reference


@pytest.mark.parametrize(
    "parameter, phrases",
    [
        pytest.param(
            "ccdf/income/get_on_fpg_rate",
            (
                "income eligibility effective July 1, 2023",
                "reimbursement rates effective July 30, 2023",
                "CCDF applications under the expanded limit opened August 1, 2023",
            ),
            id="bulletin",
        ),
        pytest.param(
            "ssp/rcap/per_diem/licensed",
            (
                "room and board provider-expense maximum of $39.35 per day beginning January 1, 2004",
                "uniform reimbursement of $39.35 began in April 2003",
                "the parties reported $49.35 in July 2008",
            ),
            id="licensed",
        ),
        pytest.param(
            "ssp/rcap/per_diem/unlicensed",
            (
                "county-home gross monthly income ceiling used to infer the $37 per diem",
            ),
            id="unlicensed",
        ),
    ],
)
def test_parameter_reference_explains_source(parameter, phrases):
    path = PACKAGE / "parameters" / FSSA / f"{parameter}.yaml"
    references = yaml.safe_load(path.read_text(encoding="utf-8"))["metadata"][
        "reference"
    ]
    titles = "\n".join(reference["title"] for reference in references)
    for phrase in phrases:
        assert phrase in titles
