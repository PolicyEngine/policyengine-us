from policyengine_us.model_api import *


class medicaid_child_buy_in_annual_premium(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Annual paid Medicaid child disability buy-in premiums"
    unit = USD
    documentation = (
        "Charge North Dakota's individual premium for each covered child. Use one "
        "bill per modeled family in Colorado, Louisiana and Texas. Texas uses "
        "the lowest quote among covered recipients. Assign a shared bill to "
        "the tax unit of the first recipient with the selected quote."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-115",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-6200-determining-family-unit",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-7200-premiums-multiple-mbic-eligible-families",
    )

    def formula_2026(tax_unit, period, parameters):
        person = tax_unit.members
        if not person("is_child_disability_buy_in_for_medicaid", period).any():
            return 0
        state = person.household("state_code_str", period)
        index = np.arange(person.count)
        enrolled = person("medicaid_enrolled", period)
        total = 0
        for month in period.get_subperiods(MONTH):
            category = person("medicaid_category_monthly", month)
            covered = category == category.possible_values.CHILD_DISABILITY_BUY_IN
            participating = (
                covered
                & enrolled
                & person("medicaid_covered_in_month_if_enrolled", month)
            )
            if not participating.any():
                continue
            charge = person("medicaid_child_buy_in_premium", month)
            # Texas N-7200 includes zero-dollar quotes. Nonparticipants
            # cannot waive the premium for an otherwise billable family.
            amount = where(
                state == "TX",
                person.family.min(where(participating, charge, np.inf)),
                person.family.max(where(participating, charge, 0)),
            )
            matches = participating & (charge == amount)
            first = person.family.min(where(matches, index, person.count))
            billed = participating & ((state == "ND") | (index == first))
            total = total + tax_unit.sum(where(billed, charge, 0))
        return total
