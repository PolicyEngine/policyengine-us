from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.holders.helpers import get_stored_input

from policyengine_us.model_api import MONTH, np
from policyengine_us.tools.msp_inputs import MSP_PAYMENT_ALLOCATION
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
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


def _msp_payment_allocation(person, month):
    simulation = person.simulation
    marker = simulation.get_holder(MSP_PAYMENT_ALLOCATION)
    # Track this read even when no marker exists. An explicit payment can change
    # the marker without changing the dollar amount.
    marker._record_store(month, next_sequence_number())
    abolished = simulation.tax_benefit_system.parameters(month).gov.abolitions
    # Check membership first, as system.py does: CI found no abolition
    # parameter for this marker in some simulations.
    if marker.variable.is_neutralized or (
        MSP_PAYMENT_ALLOCATION in abolished and abolished[MSP_PAYMENT_ALLOCATION]
    ):
        return None

    payment_holder = simulation.get_holder("msp")
    payment_branch = payment_holder._branch_storing(month, simulation.branch_name)
    if payment_branch is None:
        return None
    # The marker describes only the payment stored on the same branch.
    return get_stored_input(marker, month, payment_branch)


def reported_msp_participation(person, period, *, require_monthly_report=False):
    """Find reported MSP payments, using dated evidence where timing matters."""
    participates = person.filled_array(False)
    for month in period.get_subperiods(MONTH):
        payment = monthly_input(person, month, "msp")
        if payment is not None:
            received_payment = payment > 0
            if require_monthly_report and received_payment.any():
                allocated = _msp_payment_allocation(person, month)
                if allocated is not None:
                    received_payment &= ~allocated
            participates |= received_payment
    return participates
