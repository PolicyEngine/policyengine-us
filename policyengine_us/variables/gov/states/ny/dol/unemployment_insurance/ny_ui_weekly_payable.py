from policyengine_us.model_api import *


class ny_ui_weekly_payable(Variable):
    """Weekly payment after N.Y. Labor Law §§ 523, 525, and 590(5)(c).

    The partial benefit credit is the greater of half the weekly benefit rate
    and $100, raised to a whole dollar (§ 525). Each week pays the rate less
    the claimed week's remuneration above the credit (§ 590(5)(c)), so
    remuneration at or above the rate plus the credit pays nothing; such a
    week is not an effective week (§ 523). Hours worked do not enter. NYSDOL
    applied hours-based partial rules until its Unemployment Services system
    launched on November 12, 2026; the model follows the statute (see ny_ui;
    source-conflict candidate us-ny:ui-partial-benefit-hours-tiers).
    """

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
        # Claimant Handbook (TC 320 (11/26)), PDF pages 27-29
        "https://itswebny.widen.net/content/ibt9hccoxd/original/Unemployment-Insurance-Claimant-Handbook.pdf#page=27",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.dol.unemployment_insurance.partial
        rate = person("ny_ui_weekly_benefit_amount", period)
        earnings = person("ny_ui_gross_weekly_earnings", period)
        # Section 525 rounds a fractional credit up to the next whole dollar.
        credit = max_(np.ceil(rate * p.rate), p.minimum_credit)
        return max_(rate - max_(earnings - credit, 0), 0)
