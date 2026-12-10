from policyengine_us.model_api import *


class co_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Colorado UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "co_ui_monetarily_eligible"
    reference = (
        # PDF pages 1325, 1333.
        "https://olls.info/crs/crs2026-title-08.pdf#page=1325",
        "https://content.leg.colorado.gov/sites/default/files/2022a_234_signed.pdf#page=3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.cdle.unemployment_insurance.partial
        wba = person("co_ui_weekly_benefit_amount", period)
        earnings = person("co_ui_gross_weekly_earnings", period)
        # § 8-73-103(1), not the 25% in § 8-73-102(4)(a), governs partial benefits.
        # § 8-73-103(1) as amended by SB22-234: disregard 50% of WBA;
        # reduce dollar-for-dollar above the disregard and round down.
        reduction = max_(earnings - p.disregard_rate * wba, 0)
        # § 8-73-107(1)(f): wages for the week must be strictly below WBA.
        return where(earnings < wba, np.floor(max_(wba - reduction, 0)), 0)
