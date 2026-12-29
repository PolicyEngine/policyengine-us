from policyengine_us.model_api import MONTH, np
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.tools.part_d_lis_payment_inputs import (
    msp_payment_entered,
    payment_allocation,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


def lis_residence_eligible(person, period, parameters):
    p = parameters(period).gov.hhs.medicare.part_d.low_income_subsidy.eligibility
    state = person.household("state_code_str", period)
    return ~np.isin(state, p.ineligible_jurisdictions)


def full_benefit_medicaid_enrolled(person, period):
    """Separate Title XIX enrollment from coverage through state-only routes."""
    federal_status = "is_federal_medicaid_immigration_status_eligible"
    if period.start.year < FIRST_MODELED_YEAR:
        # The Medicaid screening parameters are unavailable this far back.
        # Use reported enrollment as the proxy for full benefits and apply
        # any reported exclusions without rerunning Medicaid eligibility.
        enrolled = annual_input(person, period, "medicaid_enrolled")
        if enrolled is None or not np.any(enrolled):
            return person.filled_array(False)
        federal_eligible = annual_input(person, period, federal_status)
        if federal_eligible is not None:
            enrolled = enrolled & federal_eligible
        for route in (
            "il_hbi_eligible",
            "ri_medicaid_state_funded_postpartum_eligible",
        ):
            state_only = annual_input(person, period, route)
            if state_only is not None:
                enrolled = enrolled & np.logical_not(state_only)
        return enrolled

    enrolled = person("medicaid_enrolled", period)
    if not enrolled.any():
        return enrolled

    enrolled = enrolled & person(federal_status, period)
    state_only_route = enrolled & (
        person("il_hbi_eligible", period)
        | person("ri_medicaid_state_funded_postpartum_eligible", period)
    )
    if not state_only_route.any():
        return enrolled

    # In Illinois and Rhode Island, the state pathway can coexist with a
    # federal category. The federal work requirement applies to that category.
    category = person("medicaid_category", period)
    title_xix = (category != category.possible_values.NONE) & ~person(
        "is_medicaid_ineligible_due_to_work_requirement", period
    )
    return enrolled & (~state_only_route | title_xix)


def ssi_receipt(person, month, *, dated_only):
    """Only a dated cash payment or receipt report establishes carryover."""
    paid = person("ssi", month) > 0
    reported = monthly_input(person, month, "receives_ssi")
    if dated_only:
        allocated = payment_allocation(person, month, "ssi")
        if allocated is not None:
            paid = paid & ~allocated
        if reported is not None:
            allocated = payment_allocation(person, month, "receives_ssi")
            if allocated is not None:
                reported = reported & ~allocated
    return paid if reported is None else paid | reported


def dated_ssi_receipt(person, period):
    receives_ssi = person.filled_array(False)
    for month in period.get_subperiods(MONTH):
        receives_ssi = receives_ssi | ssi_receipt(person, month, dated_only=True)
    return receives_ssi


def first_automatic_month(person, period):
    """Section 1619(b) status alone counts only through full-benefit Medicaid."""
    medicaid = full_benefit_medicaid_enrolled(person, period)
    first = np.where(medicaid, 1, 0)
    for month in period.get_subperiods(MONTH):
        if np.all(first == 1):
            break
        # An undated MSP total confirms participation without a start date.
        undated = msp_payment_entered(person, month, dated=False)
        first = np.where(undated, 1, first)
        qualifies = ssi_receipt(person, month, dated_only=False) | msp_payment_entered(
            person, month, dated=True
        )
        first = np.where((first == 0) & qualifies, month.start.month, first)
    return first


def msp_eligible_in_month(person, month):
    """MSP eligibility in a month: modeled from 2015, supplied before then."""
    if month.start.year >= FIRST_MODELED_YEAR:
        return person("msp_eligible", month)
    # Modeled MSP eligibility needs federal Medicaid screening parameters.
    supplied = monthly_input(person, month, "msp_eligible")
    return person.filled_array(False) if supplied is None else supplied


def msp_eligibility_proxy(person, period):
    """Find MSP eligibility in any month, to stand in for participation."""
    eligible = person.filled_array(False)
    for month in period.get_subperiods(MONTH):
        eligible |= msp_eligible_in_month(person, month)
    return eligible


def reported_msp_participation(person, period):
    """Find reported MSP payments, dated or not."""
    participates = person.filled_array(False)
    for month in period.get_subperiods(MONTH):
        participates |= msp_payment_entered(person, month, dated=True)
        participates |= msp_payment_entered(person, month, dated=False)
    return participates


def dated_msp_participation(person, period, *, use_eligibility):
    """Find MSP participation in these months of a year.

    A payment entered for a month counts in that month. A yearly total
    confirms participation without its months, so it counts in a month in
    which the person is also eligible for the program, if use_eligibility.
    """
    participates = person.filled_array(False)
    for month in period.get_subperiods(MONTH):
        participates |= msp_payment_entered(person, month, dated=True)
        if not use_eligibility:
            continue
        undated = msp_payment_entered(person, month, dated=False)
        if undated.any():
            participates |= undated & msp_eligible_in_month(person, month)
    return participates
