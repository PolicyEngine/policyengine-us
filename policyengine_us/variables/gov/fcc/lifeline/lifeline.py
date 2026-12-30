from policyengine_us.model_api import *
from policyengine_us.variables.gov.fcc.lifeline.is_lifeline_eligible import (
    categorically_eligible,
)
from policyengine_us.variables.gov.fcc.lifeline.is_lifeline_income_eligible import (
    california_months,
    cents,
    entered,
    lifeline_ratio,
)


def monthly_bills(spm_unit, period, phone_cost):
    """Each month's phone and broadband bill, and which homes entered one.

    A blank month gets an equal share of what the entered bills leave of the
    year's cost. A bill that Core carries forward doesn't count as entered.
    """
    name = "fcc_monthly_broadband_cost"
    bills = np.full((MONTHS_IN_YEAR, spm_unit.count), -1.0)
    for index, month in enumerate(period.get_subperiods(MONTH)):
        if has_input_for_period(spm_unit.simulation, name, month):
            bills[index] = np.round(spm_unit(name, month).astype(np.float64), 2)
    known = bills >= 0
    year_cost = spm_unit("broadband_cost", period).astype(np.float64)
    rest = max_(year_cost - where(known, bills, 0).sum(axis=0), 0)
    share = rest / max_((~known).sum(axis=0), 1)
    phone = phone_cost.astype(np.float64) / MONTHS_IN_YEAR
    return where(known, bills, share) + phone, known.any(axis=0)


class lifeline(Variable):
    value_type = float
    entity = SPMUnit
    label = "Lifeline"
    documentation = (
        "Amount of Lifeline phone and broadband benefit. "
        "From 2025 on, bills entered by the month limit the discount month by month."
    )
    definition_period = YEAR
    unit = USD
    defined_for = "is_lifeline_eligible"
    reference = "https://www.law.cornell.edu/cfr/text/47/54.403"

    def formula(spm_unit, period, parameters):
        # NB: Only one Lifeline benefit is available per SPM unit, per:
        # https://www.law.cornell.edu/cfr/text/47/54.409#c
        p = parameters(period).gov
        base_amount = p.fcc.lifeline.amount.standard
        household = spm_unit.household
        is_rural_tribal = and_(household, period, ["is_rural", "is_on_tribal_land"])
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

        federal_monthly_amount = (
            base_amount
            + is_rural_tribal * p.fcc.lifeline.amount.rural_tribal_supplement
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
        months = np.zeros(spm_unit.count, dtype=np.int32)
        state_only = np.zeros(spm_unit.count, dtype=bool)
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
                    state_only &= ~categorically_eligible(spm_unit, period, parameters)
                    # State-only eligibility does not confer the federal Tribal supplement.
                    # Spread annual service charges evenly over eligible months.
                    bill = cents(phone_cost) + cents(spm_unit("broadband_cost", period))
                    covered_bill = np.rint(bill * months / MONTHS_IN_YEAR) / 100
                    state_amount = min_(covered_bill, months * ca.max_amount)
                    max_amount = where(state_only, state_amount, max_amount)
        if period.start.year >= 2025:
            bills, by_month = monthly_bills(spm_unit, period, phone_cost)
            if by_month.any():
                # California's income limits only rise during a year, so a home
                # that meets them in some months meets them in the last ones.
                number = np.arange(1, MONTHS_IN_YEAR + 1)[:, None]
                skipped = where(state_only, MONTHS_IN_YEAR - months, 0)
                limit = where(state_only, ca.max_amount, total_monthly_amount)
                discounts = (min_(bills, limit) * (number > skipped)).sum(axis=0)
                discounts += where(state_only, 0, ks_supplement_amount)
                max_amount = where(by_month, np.round(discounts, 2), max_amount)
        phone_broadband_cost = add(spm_unit, period, ["phone_cost", "broadband_cost"])
        return min_(phone_broadband_cost, max_amount)
