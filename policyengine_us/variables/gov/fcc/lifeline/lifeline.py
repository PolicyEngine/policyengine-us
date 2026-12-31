from policyengine_us.model_api import *
from policyengine_us.variables.gov.fcc.lifeline.is_lifeline_income_eligible import (
    california_months,
    cents,
    entered,
    lifeline_ratio,
)


class lifeline(Variable):
    value_type = float
    entity = SPMUnit
    label = "Lifeline"
    documentation = "Amount of Lifeline phone and broadband benefit"
    definition_period = YEAR
    unit = USD
    defined_for = "is_lifeline_eligible"
    reference = "https://www.ecfr.gov/current/title-47/section-54.403"

    def formula(spm_unit, period, parameters):
        # NB: Only one Lifeline benefit is available per SPM unit, per:
        # https://www.law.cornell.edu/cfr/text/47/54.409#c
        p = parameters(period).gov
        base_amount = p.fcc.lifeline.amount.standard
        household = spm_unit.household
        # 47 CFR 54.403(a)(3) and 54.400(e): Tribal residence, not
        # rural residence, qualifies eligible households for the supplement.
        # The rural limit adopted in 2017 never took effect (88 FR 34782).
        is_on_tribal_land = household("is_on_tribal_land", period)
        state_code = household("state_code_str", period)

        # Check for state-specific Lifeline programs
        STATES_WITH_LIFELINE = ["ca", "or"]
        for state in STATES_WITH_LIFELINE:
            state_params = p.states[state].fcc.lifeline
            if hasattr(state_params, "in_effect") and state_params.in_effect:
                base_amount = where(
                    state_code == state.upper(),
                    state_params.max_amount,
                    base_amount,
                )

        # Texas expands eligibility to 150% of poverty. Keep existing rural
        # support, but extend it only under the federal 135% or program test.
        gets_tribal_supplement = is_on_tribal_land & (
            (state_code != "TX")
            | household("is_rural", period)
            | spm_unit("tx_lifeline_meets_federal_test", period)
        )
        federal_monthly_amount = (
            base_amount
            + gets_tribal_supplement * p.fcc.lifeline.amount.rural_tribal_supplement
        )
        # Get TX supplement for the specific month (now properly defined as MONTH period)
        tx_supplement = spm_unit("tx_lifeline_supplement", period.first_month)
        ks_supplement = spm_unit("ks_lifeline_supplement", period.first_month)
        phone_cost = spm_unit("phone_cost", period)
        # Service type is not represented separately, so standalone
        # voice-only federal discount limits are not modeled here.
        ks_supplement_amount = min_(phone_cost, ks_supplement * MONTHS_IN_YEAR)
        total_monthly_amount = federal_monthly_amount + tx_supplement
        max_amount = total_monthly_amount * MONTHS_IN_YEAR + ks_supplement_amount
        ca = p.states.ca.fcc.lifeline
        if ca.in_effect and (state_code == "CA").any():
            override = entered(spm_unit, "is_lifeline_eligible", period) | entered(
                spm_unit, "is_lifeline_income_eligible", period
            )
            if not override.all():
                ratio, supplied = lifeline_ratio(spm_unit, period)
                months = california_months(
                    spm_unit, period, parameters, ratio, supplied
                )
                state_only = (
                    (months > 0)
                    & ~override
                    & (ratio > np.float32(p.fcc.lifeline.fpg_limit))
                )
                if state_only.any():
                    state_only &= ~spm_unit(
                        "is_lifeline_categorically_eligible", period
                    )
                    # State-only eligibility does not confer the federal Tribal supplement.
                    # California discounts a home phone or a cell phone, not internet.
                    # Spread the year's phone bill evenly over eligible months.
                    bill = cents(phone_cost)
                    covered_bill = np.rint(bill * months / MONTHS_IN_YEAR) / 100
                    state_amount = min_(covered_bill, months * ca.max_amount)
                    max_amount = where(state_only, state_amount, max_amount)
        phone_broadband_cost = add(spm_unit, period, ["phone_cost", "broadband_cost"])
        return min_(phone_broadband_cost, max_amount)
