from policyengine_us.model_api import MONTH, np
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


def lis_residence_eligible(person, period, parameters):
    p = parameters(period).gov.hhs.medicare.part_d.low_income_subsidy.eligibility
    state = person.household("state_code_str", period)
    return ~np.isin(state, p.ineligible_jurisdictions)


def full_benefit_medicaid_enrolled(person, period):
    """Separate Title XIX enrollment from coverage through state-only routes."""
    enrolled = person("medicaid_enrolled", period)
    if not enrolled.any():
        return enrolled

    enrolled = enrolled & person(
        "is_federal_medicaid_immigration_status_eligible", period
    )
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


def reported_msp_participation(person, period):
    """Find reported MSP payments without treating modeled amounts as receipt."""
    participates = person.filled_array(False)
    for month in period.get_subperiods(MONTH):
        payment = monthly_input(person, month, "msp")
        if payment is not None:
            participates |= payment > 0
    return participates
