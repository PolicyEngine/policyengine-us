from policyengine_us.model_api import *


class ny_ui_weekly_payable(Variable):
    """Weekly payment after N.Y. Labor Law §§ 523, 525, and 590(5)(c)."""

    value_type = float
    entity = Person
    label = "New York UI weekly payable benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "ny_ui_monetarily_eligible"
    reference = (
        "https://www.nysenate.gov/legislation/laws/LAB/523",
        "https://www.nysenate.gov/legislation/laws/LAB/525",
        "https://www.nysenate.gov/legislation/laws/LAB/590",
        "https://dol.ny.gov/services/ui/partial",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance.partial
        rate = person("ny_ui_weekly_benefit_amount", period)
        earnings = person("ny_ui_gross_weekly_earnings", period)
        # Section 525 rounds a fractional credit up to the next whole dollar.
        credit = max_(np.ceil(rate * p.rate), p.minimum_credit)
        return max_(rate - max_(earnings - credit, 0), 0)
