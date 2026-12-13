import pytest

from policyengine_us import Simulation


@pytest.mark.parametrize(
    "year, expected_credit, reads_count",
    [(2017, 0, False), (2020, 500, True), (2021, 1_050, False)],
)
def test_nj_cdcc_reads_form_2441_count_only_when_the_limit_applies(
    year, expected_credit, reads_count
):
    simulation = Simulation(
        situation={
            "people": {"person": {}},
            "tax_units": {
                "tax_unit": {
                    "members": ["person"],
                    "nj_taxable_income": {year: 20_000},
                    "cdcc": {year: 2_100},
                    "nj_cdcc_qualifying_individuals": {year: 1},
                }
            },
            "households": {
                "household": {"members": ["person"], "state_code": {year: "NJ"}}
            },
        },
        trace=True,
    )

    assert simulation.calculate("nj_cdcc", year)[0] == expected_credit
    dependencies = {node.name for node in simulation.tracer.trees[-1].children}
    assert ("nj_cdcc_qualifying_individuals" in dependencies) == reads_count
