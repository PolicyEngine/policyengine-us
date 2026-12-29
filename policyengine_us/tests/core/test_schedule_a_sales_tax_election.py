import pytest

from policyengine_us import Simulation

YEAR = 2024
LINE_5A = "state_and_local_sales_or_income_tax"
ELECTION = "state_and_local_tax_election"


def _simulation(**tax_unit_inputs):
    years = (YEAR, YEAR + 1)
    amounts = {
        "adjusted_gross_income": 80_000,
        "state_sales_tax": 2_000,
        "state_withheld_income_tax": 1_000,
        "local_sales_tax": 0,
        "local_income_tax": 0,
    }
    return Simulation(
        situation={
            "people": {"filer": {"age": {year: 40 for year in years}}},
            "households": {
                "home": {
                    "members": ["filer"],
                    "state_code": {year: "VA" for year in years},
                }
            },
            "tax_units": {
                "return": {
                    "members": ["filer"],
                    **{
                        name: {year: value for year in years}
                        for name, value in amounts.items()
                    },
                    **tax_unit_inputs,
                }
            },
        }
    )


def _outputs(simulation, year=YEAR):
    return [
        simulation.calculate(name, year).item()
        for name in (LINE_5A, "va_itemized_deductions")
    ]


@pytest.mark.parametrize(
    "variable, value", [(LINE_5A, [1_000]), (ELECTION, ["INCOME_TAX"])]
)
@pytest.mark.parametrize("calculated_first", [True, False])
def test_branch_input_after_calculating_line_5a(variable, value, calculated_first):
    branch = _simulation().get_branch("reported")
    if calculated_first:
        assert _outputs(branch) == [2_000, 2_000]
    branch.set_input(variable, YEAR, value)
    assert _outputs(branch) == [1_000, 0]


def test_root_amount_after_calculating_line_5a():
    simulation = _simulation()
    assert simulation.calculate(LINE_5A, YEAR).item() == 2_000
    simulation.set_input(LINE_5A, YEAR, [1_000])
    assert _outputs(simulation) == [1_000, 0]


def test_root_election_after_dropping_computed_values():
    simulation = _simulation()
    assert _outputs(simulation) == [2_000, 2_000]
    simulation.set_input(ELECTION, YEAR, ["INCOME_TAX"])
    simulation.drop_computed_arrays()
    assert _outputs(simulation) == [1_000, 0]


def test_election_does_not_carry_into_the_next_year():
    simulation = _simulation(**{ELECTION: {YEAR: "INCOME_TAX"}})
    assert _outputs(simulation) == [1_000, 0]
    assert _outputs(simulation, YEAR + 1) == [2_000, 2_000]


def test_deleting_a_second_year_election_restores_the_larger_tax():
    simulation = _simulation(**{ELECTION: {YEAR: "INCOME_TAX", YEAR + 1: "INCOME_TAX"}})
    simulation.delete_arrays(ELECTION, str(YEAR + 1))
    assert _outputs(simulation, YEAR + 1) == [2_000, 2_000]
