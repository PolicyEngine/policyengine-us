from policyengine_us import Simulation


def test_combined_tax_supplied_after_calculating_election():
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
    cached = simulation.get_branch("cached")
    fresh = simulation.get_branch("fresh")
    assert cached.calculate("state_and_local_sales_tax_elected", year).tolist() == [
        True
    ]
    for branch in (cached, fresh):
        branch.set_input("state_and_local_sales_or_income_tax", year, [1000])
    results = [
        (
            branch.calculate("state_and_local_sales_tax_elected", year).tolist(),
            branch.calculate("va_itemized_deductions", year).tolist(),
        )
        for branch in (cached, fresh)
    ]
    assert results == [([False], [0]), ([False], [0])]

    assert simulation.calculate("state_and_local_sales_tax_elected", year).tolist() == [
        True
    ]
    simulation.set_input("state_and_local_sales_or_income_tax", year, [1000])
    assert simulation.calculate("state_and_local_sales_tax_elected", year).tolist() == [
        False
    ]
    assert simulation.calculate("va_itemized_deductions", year).tolist() == [0]
