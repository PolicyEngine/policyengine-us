from policyengine_us.model_api import *
from policyengine_us.variables.gov.fcc.lifeline.lifeline_first_month import (
    coverage_start,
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
    return where(known, bills, share) + phone, known


class lifeline_monthly_rate(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    label = "Monthly Lifeline rate before the bill limit and Kansas phone supplement"
    definition_period = YEAR
    quantity_type = STOCK
    unit = USD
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
        return federal_monthly_amount + tx_supplement


class lifeline(Variable):
    value_type = float
    entity = SPMUnit
    label = "Lifeline"
    documentation = (
        "Amount of Lifeline phone and broadband benefit. Entered bills limit "
        "December-only coverage in 2016, coverage starting after January in "
        "2017 through 2024 and all coverage from 2025."
    )
    definition_period = YEAR
    unit = USD
    defined_for = "is_lifeline_eligible"
    reference = "https://www.ecfr.gov/current/title-47/section-54.403"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        state_code = spm_unit.household("state_code_str", period)
        ks_supplement = spm_unit("ks_lifeline_supplement", period.first_month)
        phone_cost = spm_unit("phone_cost", period)
        # Service type is not represented separately, so standalone
        # voice-only federal discount limits are not modeled here.
        first = coverage_start(spm_unit, period)
        covered = MONTHS_IN_YEAR + 1 - first
        share = covered / MONTHS_IN_YEAR
        ks_supplement_amount = min_(phone_cost * share, ks_supplement * covered)
        total_monthly_amount = spm_unit("lifeline_monthly_rate", period)
        max_amount = total_monthly_amount * covered + ks_supplement_amount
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
        cost_limit = where(state_only, 1, share) * phone_broadband_cost
        if period.start.year >= 2016:
            bills, known = monthly_bills(spm_unit, period, phone_cost)
            # Homes that qualify only by California's income limits get a discount
            # for a phone, not internet. Only the internet bill comes by the month.
            by_month = known.any(axis=0) & ~state_only
            # The program test starts in December 2016. Eleven earlier bills
            # and the annual total determine December just like a direct entry.
            if period.start.year == 2016:
                by_month &= (first == MONTHS_IN_YEAR) & (
                    known[-1] | known[:-1].all(axis=0)
                )
            # Before 2025, keep the annual calculation for full-year coverage.
            if period.start.year < 2025:
                by_month &= first > 1
            if by_month.any():
                active = np.arange(1, MONTHS_IN_YEAR + 1)[:, None] >= first
                # The covered bills already exclude months before eligibility.
                active_cost = np.round(where(active, bills, 0).sum(axis=0), 2)
                cost_limit = where(by_month, active_cost, cost_limit)
                discounts = where(active, min_(bills, total_monthly_amount), 0).sum(
                    axis=0
                )
                discounts += ks_supplement_amount
                max_amount = where(by_month, np.round(discounts, 2), max_amount)
        return min_(cost_limit, max_amount)
