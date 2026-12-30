from policyengine_us.model_api import *


class medicaid_child_home_care_annual_premium(Variable):
    entity = TaxUnit
    value_type = float
    unit = USD
    definition_period = YEAR
    label = "Annual family premiums for Arkansas TEFRA and Idaho Katie Beckett"
    documentation = (
        "Count one family bill in each month of actual home care coverage. "
        "Assign the bill to the tax unit of the first covered child with "
        "that assessment. An unpaid Idaho premium does not end eligibility."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ark-state-annl-rpt-jan-dec-2024.pdf#page=14",
        "https://healthandwelfare.idaho.gov/services-programs/medicaid-health/katie-beckett",
    )

    def formula_2026(tax_unit, period, parameters):
        person = tax_unit.members
        state = person.household("state_code_str", period)
        supported = np.isin(state, ["AR", "ID"])
        if not supported.any():
            return 0
        enrolled = supported & person("medicaid_enrolled", period)
        if not enrolled.any():
            return 0
        index = np.arange(person.count)
        total = 0
        for month in period.get_subperiods(MONTH):
            category = person("medicaid_category_monthly", month)
            selected = enrolled & (category == category.possible_values.CHILD_HOME_CARE)
            if not selected.any():
                continue
            covered = selected & person("medicaid_covered_in_month_if_enrolled", month)
            premium = person("medicaid_child_home_care_premium", month)
            amount = person.family.max(where(covered, max_(premium, 0), 0))
            matches = covered & (premium == amount)
            first = person.family.min(where(matches, index, person.count))
            total += tax_unit.sum(where(matches & (index == first), amount, 0))
        return total
