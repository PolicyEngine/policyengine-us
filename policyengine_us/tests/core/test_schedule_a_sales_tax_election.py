from policyengine_us import Simulation


def test_inputs_supplied_after_calculating_the_election():
    year = 2024
    simulation = Simulation(
        situation={
            "people": {"filer": {"age": {year: 40}}},
            "households": {"home": {"members": ["filer"], "state_code": {year: "VA"}}},
            "tax_units": {
                "return": {
                    "members": ["filer"],
                    "adjusted_gross_income": {year: 80000},
                    "state_sales_tax": {year: 2000},
                    "state_withheld_income_tax": {year: 1000},
                    "local_sales_tax": {year: 0},
                    "local_income_tax": {year: 0},
                }
            },
        }
    )
    for name, variable, value in (
        ("amount", "state_and_local_sales_or_income_tax", [1000]),
        ("election", "state_and_local_tax_election", ["INCOME_TAX"]),
    ):
        cached = simulation.get_branch(f"cached_{name}")
        fresh = simulation.get_branch(f"fresh_{name}")
        assert cached.calculate("state_and_local_sales_tax_elected", year).tolist() == [
            True
        ]
        for branch in (cached, fresh):
            branch.set_input(variable, year, value)
            assert branch.calculate(
                "state_and_local_sales_tax_elected", year
            ).tolist() == [False]
            assert branch.calculate("va_itemized_deductions", year).tolist() == [0]
