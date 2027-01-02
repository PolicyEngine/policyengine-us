from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.dc_ccsp_eligible import (
    in_free_place,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
)


class dc_ccsp_payment_above_bill(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "DC Child Care Subsidy Program (CCSP) payment above provider bills"
    documentation = (
        "In a family with a confirmed free place, the part of the payment "
        "above the subsidized children's charges less the family copayment. "
        "The provider keeps it, and the family still owes the copayment."
    )
    defined_for = "dc_ccsp_eligible"
    # Section 12
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=39"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        free = in_free_place(person, period)
        # An entered payment doesn't say which charges it covers.
        if not free.any() or has_input_for_period(
            spm_unit.simulation, "dc_ccsp", period
        ):
            return spm_unit.filled_array(0)
        payable = child_rule(
            person, period, "dc_ccsp_eligible", "dc_ccsp_payable_child"
        )
        subsidized = payable & (person("dc_ccsp_maximum_subsidy_amount", period) > 0)
        charge = person("pre_subsidy_childcare_expenses", period.this_year)
        covered = spm_unit.sum(where(subsidized, charge, 0)) / MONTHS_IN_YEAR
        payment = spm_unit("dc_ccsp", period)
        above = payment + spm_unit("dc_ccsp_copay", period) - covered
        # Less than half a cent is a residue of the stored monthly amounts.
        confirmed = spm_unit.any(free) & (above > 0.005)
        return where(confirmed, min_(above, payment), 0)
