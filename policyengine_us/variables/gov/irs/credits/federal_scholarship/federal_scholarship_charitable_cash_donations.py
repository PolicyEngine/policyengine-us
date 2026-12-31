from policyengine_us.model_api import *


class federal_scholarship_charitable_cash_donations(Variable):
    value_type = float
    entity = Person
    label = "Charitable cash donations after scholarship credit exclusions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s25F/",
        # Proposed 1.25F-2(f) excludes credit carried forward as well as used.
        "https://www.govinfo.gov/content/pkg/FR-2026-10-02/html/2026-20277.htm",
    )

    def formula(person, period, parameters):
        return person("charitable_cash_donations_50_pct_after_state_credits", period)

    def formula_2027_01_01(person, period, parameters):
        cash = person("charitable_cash_donations_50_pct_after_state_credits", period)
        if not parameters(period).gov.irs.credits.federal_scholarship.in_effect:
            return cash

        federal_exclusion = person("federal_scholarship_tax_credit_person", period)
        return max_(cash - max_(federal_exclusion, 0), 0)
