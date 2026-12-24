from policyengine_us.model_api import MONTH, np
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.tools.part_d_lis_payment_inputs import (
    payment_allocation,
    payment_entered_for_month,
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


def dated_ssi_receipt(person, period):
    """Use monthly SSI amounts except those allocated from an annual input."""
    receives_ssi = person.filled_array(False)
    for month in period.get_subperiods(MONTH):
        received_payment = person("ssi", month) > 0
        if received_payment.any():
            allocated = payment_allocation(person, month, "ssi")
            if allocated is not None:
                received_payment &= ~allocated
        receives_ssi |= received_payment
    return receives_ssi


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
        payment = monthly_input(person, month, "msp")
        if payment is not None:
            participates |= payment > 0
    return participates


def reported_msp_participation_within(person, period):
    """Find reported MSP participation within some months of a year.

    A dated payment counts in its own month. An annual total confirms
    participation without its months, so it counts if the person is also
    eligible for the program in one of these months. Which months Core splits a
    total over depends on the months entered, sometimes on other people's, and
    says nothing about timing.
    """
    months = period.get_subperiods(MONTH)
    participates = person.filled_array(False)
    undated_total = person.filled_array(0.0)
    for month in period.this_year.get_subperiods(MONTH):
        payment = monthly_input(person, month, "msp")
        if payment is None or not np.any(payment > 0):
            continue
        allocated = payment_allocation(person, month, "msp")
        if allocated is None:
            allocated = person.filled_array(False)
        undated_total = undated_total + np.where(allocated, payment, 0)
        if month in months:
            entered = payment_entered_for_month(person, month, "msp")
            dated = ~allocated if entered is None else ~allocated & entered
            participates |= (payment > 0) & dated
    # Core stores each month's share as a 32-bit number, so round to the cent.
    # When dated payments add up to the total, that leaves nothing.
    undated = np.round(undated_total, 2) >= 0.01
    if undated.any():
        participates |= undated & msp_eligibility_proxy(person, period)
    return participates
