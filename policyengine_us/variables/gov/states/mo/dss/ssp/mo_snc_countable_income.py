from policyengine_us.model_api import *


class mo_snc_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Missouri SNC countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MO
    documentation = (
        "Approximates Supplemental Nursing Care countable income from modeled "
        "cash income sources; Missouri-specific exclusions, overhead expenses, "
        "and supported employment disregards are not modeled. Positive annual "
        "unemployment compensation is allocated equally across supplied receipt "
        "months, or across the year when no receipt month is supplied."
    )
    reference = (
        "https://dssmanuals.mo.gov/supplemental-nursing-care/0610-000-00/0610-005-00/",
        "https://dssmanuals.mo.gov/supplemental-nursing-care/0610-000-00/0610-010-00/",
        "https://dssmanuals.mo.gov/supplemental-nursing-care/0610-000-00/0610-025-00/",
        "https://revisor.mo.gov/main/OneSection.aspx?section=288.380",
    )

    def formula(person, period, parameters):
        other_income = add(person, period, ["market_income", "social_security", "ssi"])
        year = period.this_year
        # A direct prior-year repayment does not reduce current cash income.
        annual_unemployment = max_(person("total_unemployment_compensation", year), 0)
        monthly_unemployment = annual_unemployment / MONTHS_IN_YEAR

        # Use supplied receipt months. SNAP also estimates dates from weeks unemployed.
        receipt = "is_receiving_unemployment_compensation"
        supplied_months = person.get_holder(receipt).get_input_periods(
            person.simulation.branch_name
        )
        supplied_months = [
            month for month in supplied_months if month.this_year == year
        ]
        if supplied_months:
            receipt_count = sum(
                person(receipt, month).astype(int) for month in supplied_months
            )
            monthly_unemployment = where(receipt_count > 0, 0, monthly_unemployment)
            if period in supplied_months:
                monthly_unemployment += where(
                    person(receipt, period),
                    annual_unemployment / max_(receipt_count, 1),
                    0,
                )
        return other_income + monthly_unemployment
