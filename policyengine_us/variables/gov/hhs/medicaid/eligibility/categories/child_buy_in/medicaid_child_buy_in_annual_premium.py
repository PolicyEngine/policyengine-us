from policyengine_us.model_api import *


class medicaid_child_buy_in_annual_premium(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Annual paid Medicaid child disability buy-in premiums"
    unit = USD
    documentation = (
        "Charge North Dakota's individual premium for each covered child. Use one "
        "family bill in Colorado, Louisiana and Texas, with the tax unit as the "
        "family billing unit."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-115",
    )

    def formula_2026(tax_unit, period, parameters):
        person = tax_unit.members
        if not person("is_child_disability_buy_in_for_medicaid", period).any():
            return 0
        nd = person.household("state_code_str", period) == "ND"
        enrolled = person("medicaid_enrolled", period)
        total = 0
        for month in period.get_subperiods(MONTH):
            category = person("medicaid_category_monthly", month)
            covered = category == category.possible_values.CHILD_DISABILITY_BUY_IN
            if not (covered & enrolled).any():
                continue
            charge = person("medicaid_child_buy_in_premium", month)
            billed = where(covered & enrolled, charge, 0)
            total = total + tax_unit.sum(billed * nd) + tax_unit.max(billed * ~nd)
        return total
