from policyengine_us.model_api import MONTH, np
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.tools.part_d_lis_payment_inputs import payment_allocation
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


def first_deemed_month(person, period, *, dated_only):
    """First qualifying month in this period, or zero if none is known.

    Section 1619(b) status alone does not qualify. 42 U.S.C. 1382h(b)(1)
    treats it as SSI receipt only for Title XIX, so it counts here through
    full-benefit Medicaid enrollment.
    """
    medicaid = full_benefit_medicaid_enrolled(person, period.this_year)
    # Full-benefit Medicaid enrollment is annual, so treat it as continuing
    # throughout the year unless the caller supplies a determination.
    first = np.where(medicaid, period.start.month, 0)
    for month in period.get_subperiods(MONTH):
        if np.all(first == 1) or (dated_only and np.all(first > 0)):
            break
        qualifies = person.filled_array(False)
        reported = monthly_input(person, month, "receives_ssi")
        if reported is not None:
            # Core can copy an annual flag or an earlier monthly report into
            # later months. Only a dated report establishes carryover.
            if dated_only:
                allocated = payment_allocation(person, month, "receives_ssi")
                if allocated is not None:
                    reported = reported & ~allocated
            qualifies = qualifies | reported
        for name, payment in (
            ("ssi", person("ssi", month)),
            ("msp", monthly_input(person, month, "msp")),
        ):
            if payment is None or not np.any(payment > 0):
                continue
            positive = payment > 0
            allocated = payment_allocation(person, month, name)
            if allocated is not None:
                # An undated annual total establishes participation in the
                # current year, but cannot establish second-half receipt.
                if not dated_only:
                    first = np.where(positive & allocated, 1, first)
                positive = positive & ~allocated
            qualifies = qualifies | positive
        first = np.where((first == 0) & qualifies, month.start.month, first)
    return first
