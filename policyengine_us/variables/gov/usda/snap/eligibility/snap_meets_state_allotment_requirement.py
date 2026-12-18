from policyengine_us.model_api import *


class snap_meets_state_allotment_requirement(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    default_value = True
    label = "Meets state SNAP requirement of a positive allotment"
    documentation = (
        "Some states deny categorically eligible households of three or more "
        "whose calculated allotment is zero, under 7 CFR 273.10(e)(2)(iii)(A). "
        "One- and two-person households get at least the minimum allotment, so "
        "they always meet it. California's rule is "
        "ca_snap_meets_allotment_requirement. Initial-month proration and "
        "issuance exceptions are not modeled."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(2)(iii)",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap.eligibility
        state = spm_unit.household("state_code_str", period)
        denies = np.isin(state, p.zero_benefit_denial_states)
        allotment = spm_unit("snap_allotment_before_eligibility", period)
        # This is a participation screen, not the regular net-income test.
        return ~denies | (allotment > 0)
