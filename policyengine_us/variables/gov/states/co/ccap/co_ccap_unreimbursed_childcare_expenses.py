from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.co_ccap_childcare_charges import (
    co_ccap_eligible_charges,
)


class co_ccap_unreimbursed_childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "Child care expenses after Colorado CCAP reimbursement"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        childcare = person("co_ccap_childcare_charges", period)
        spm_unit = person.spm_unit
        subsidy = spm_unit("co_ccap_subsidy", period)
        if not np.any(subsidy):
            return childcare

        covered = spm_unit.transform_and_bubble_up(
            co_ccap_covered_charges(spm_unit.reference_entity, period)
        )
        # The model prorates reimbursement across covered charges because
        # it does not track how the providers split the family fee.
        share = np.divide(
            subsidy, covered, out=np.zeros_like(subsidy), where=covered > 0
        )
        eligible = person("co_ccap_child_eligible", period)
        return max_(childcare * (1 - eligible * clip(share, 0, 1)), 0)


def co_ccap_covered_charges(spm_unit, period):
    person = spm_unit.members
    childcare = person("co_ccap_childcare_charges", period)
    return spm_unit.sum(co_ccap_eligible_charges(person, period, childcare))


def co_ccap_subsidy_exceeds_covered_charges(spm_unit, period):
    subsidy = spm_unit("co_ccap_subsidy", period)
    if not np.any(subsidy > 0):
        return spm_unit.filled_array(False)
    covered = co_ccap_covered_charges(spm_unit, period).astype(subsidy.dtype)
    return (subsidy > covered) & ~np.isclose(subsidy, covered, rtol=1e-7, atol=0)
