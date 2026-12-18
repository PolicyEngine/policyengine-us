from policyengine_us.model_api import *


class snap_meets_state_allotment_requirement(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    default_value = True
    label = "Meets state SNAP requirement of a positive allotment"
    documentation = (
        "Some states deny broad-based categorically eligible households of "
        "three or more whose calculated allotment is zero, under 7 CFR "
        "273.10(e)(2)(iii)(A), rather than certifying them with no benefit. "
        "The screen covers only households whose categorical eligibility comes "
        "from broad-based categorical eligibility, not from TANF cash or SSI. "
        "California's rule is ca_snap_meets_allotment_requirement. "
        "Initial-month proration and issuance exceptions are not modeled."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap
        state = spm_unit.household("state_code_str", period)
        denies = np.isin(state, p.eligibility.zero_benefit_denial_states)
        bbce = spm_unit("is_tanf_non_cash_eligible", period)
        # Households categorically eligible through TANF cash or SSI, as in
        # meets_snap_categorical_eligibility; Mississippi says these "cannot
        # be denied".
        person = spm_unit.members
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        cash_or_ssi_eligible = (
            spm_unit.all(receives_ssi)
            | (add(spm_unit, period, ["tanf"]) > 0)
            | spm_unit("receives_tanf", period)
        )
        larger_unit = (
            spm_unit("snap_unit_size", period) > p.min_allotment.maximum_household_size
        )
        screened = denies & bbce & ~cash_or_ssi_eligible & larger_unit
        allotment = spm_unit("snap_allotment_before_eligibility", period)
        # This is a participation screen, not the regular net-income test.
        return ~screened | (allotment > 0)
