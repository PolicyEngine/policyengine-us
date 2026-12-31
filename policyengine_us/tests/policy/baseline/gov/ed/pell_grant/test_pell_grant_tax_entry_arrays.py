"""An array of taxes set after the situation is every return's answer."""

from policyengine_us import Simulation


def test_an_array_of_taxes_answers_for_every_return():
    wages = 32_099.75
    student = {
        "age": {"2022": 33, "2024": 35},
        "is_tax_unit_head": {"2022": True, "2024": True},
        "is_full_time_college_student": {"2024": True},
        "employment_income": {"2022": wages, "2024": wages},
    }
    names = ["dollars", "cents"]
    alone = {name: {"members": [name]} for name in names}
    simulation = Simulation(
        situation={
            "people": {name: dict(student) for name in names},
            "tax_units": {
                name: {
                    "members": [name],
                    "pell_grant_uses_second_preceding_tax_year": {"2024": True},
                }
                for name in names
            },
            "marital_units": alone,
            "spm_units": alone,
            "families": alone,
            "households": {
                name: {
                    "members": [name],
                    "state_code": {"2022": "TX", "2024": "TX"},
                }
                for name in names
            },
        }
    )
    # 2022 Tax Table: 32,100 - 12,950 = 19,150 has a tax of 2,096. In cents,
    # 19,149.75 is in the row below, with 2,090. The entry says which one it was.
    simulation.set_input("pell_grant_head_income_tax_paid", 2024, [2_096, 2_090])
    in_dollars = simulation.calculate("pell_grant_worksheet_in_whole_dollars", 2024)
    assert in_dollars.tolist() == [True, True]
    assert simulation.calculate("pell_grant_primary_income", 2024).tolist() == [
        32_100,
        32_100,
    ]
    # Payroll tax 465 + 1,990 = 2,455 and an income protection allowance of 17,310.
    allowances = simulation.calculate("pell_grant_head_allowances", 2024)
    assert allowances.tolist() == [21_861, 21_855]
