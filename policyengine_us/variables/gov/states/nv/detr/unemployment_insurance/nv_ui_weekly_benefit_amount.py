from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


class nv_ui_weekly_benefit_amount(Variable):
    documentation = """
    Nevada UI weekly benefit amount: one twenty-fifth of high quarter
    wages, not less than $16 and not more than the maximum weekly benefit
    amount (NRS 612.340(1)). NRS 612.200 defines the weekly benefit amount as
    the benefit for one week of total unemployment, and NRS 612.350(2)
    computes that benefit to the next lower multiple of $1, so the amount is
    rounded down to a whole dollar.

    NRS 612.340(2) applies each maximum to benefit years beginning July 1
    through the following June 30, and the parameter dates each maximum at its
    true July 1 effective date. This YEAR variable reads the maximum in force
    on January 1 of the period, which is the one for benefit years beginning
    January 1 through June 30 of that year; a July change applies from the
    next year's run. A 2026 run caps the weekly benefit amount at $631 (the
    maximum effective July 1, 2025), even for a benefit year beginning
    July 5, 2026, which the law pays up to $657; the July 2026 maximum of $657
    applies from 2027 runs. A benefit year that began January 1 to June 30,
    2026 and continues into 2027 is also capped at $657 in the 2027 run, where
    the law keeps $631. The earliest maximum stored is the one effective
    July 1, 2024, so periods before 2025 are unsupported.

    Zero unless nv_ui_monetarily_eligible is true. For a claimant who fails
    only the test for a later benefit year, the zero is how the model works,
    not a sign that the state set no amount (see nv_ui).
    """

    value_type = float
    entity = Person
    label = "Nevada UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nv_ui_monetarily_eligible"
    reference = (
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec200",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec340",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec350",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.detr.unemployment_insurance.wba
        high_quarter_wages = max_(
            claim_wages(person)("nv_ui_high_quarter_wages", period), 0
        )
        unrounded_amount = high_quarter_wages / p.divisor
        return min_(max_(np.floor(unrounded_amount), p.min_amount), p.max_amount)
