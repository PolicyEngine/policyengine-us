from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs import (
    get_tx_ccs_gross_expenses,
)


class pre_subsidy_childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "Pre subsidy child care expenses"
    definition_period = YEAR
    # Keep omitted entries numerically zero but distinct from reported free care.
    default_value = -0.0
    unit = USD

    def formula(person, period, parameters):
        # distribute the SPM unit's childcare expenses evenly across
        # children in SPM unit's Tax units
        spm_unit = person.spm_unit
        childcare_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        is_child = person("is_child", period)
        spm_unit_count_children = add(spm_unit, period, ["is_child"])
        # avoid array divide-by-zero warning by not using where() function
        # see the following GitHub issue for more details:
        # https://github.com/PolicyEngine/policyengine-us/issues/2494
        prorated_expenses = np.zeros_like(spm_unit_count_children)
        mask = spm_unit_count_children > 0
        prorated_expenses[mask] = (
            childcare_expenses[mask] / spm_unit_count_children[mask]
        )
        return prorated_expenses * is_child


def get_childcare_bill(spm_unit, period):
    """Annual cost before subsidies, including Texas CCS provider charges."""
    bill = add(spm_unit, period, ["pre_subsidy_childcare_expenses"])
    in_texas = spm_unit.household("state_code", period) == StateCode.TX
    if in_texas.any():
        return where(in_texas, get_tx_ccs_gross_expenses(spm_unit, period), bill)
    return bill
