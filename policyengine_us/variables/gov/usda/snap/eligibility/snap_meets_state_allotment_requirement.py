from policyengine_us.model_api import *


class snap_meets_state_allotment_requirement(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    default_value = True
    label = "Meets state SNAP requirement of a positive allotment"
    documentation = (
        "Some states deny categorically eligible households of three or more "
        "whose calculated allotment is zero, under 7 CFR "
        "273.10(e)(2)(iii)(A), rather than certifying them with no benefit. "
        "The screen covers households categorically eligible through "
        "broad-based categorical eligibility, whether or not they also pass "
        "the regular income tests or receive TANF cash or SSI. Mississippi and "
        "Nebraska keep those categorically eligible through TANF cash or SSI "
        "eligible with no benefit. The screen leaves out households eligible "
        "only under the regular tests, and households categorically eligible "
        "through TANF cash or SSI that are not also broad-based categorically "
        "eligible. TANF cash receipt is read for the whole unit, not for each "
        "member. California's rule is ca_snap_meets_allotment_requirement. "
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
        # Categorical eligibility through BBCE: the financial test, and the
        # conditions of 7 CFR 273.2(j)(2)(vii) (a household whose head is
        # disqualified under the work requirements is not categorically
        # eligible), so a household eligible only under the regular tests is
        # not screened.
        bbce = spm_unit("is_tanf_non_cash_eligible", period) & spm_unit(
            "meets_snap_categorical_eligibility", period
        )
        # Households categorically eligible through TANF cash or SSI, which
        # some states keep eligible with no benefit. SSI receipt is tested
        # over SNAP household members: 7 CFR 273.2(j)(2)(ix) excludes
        # ineligible students, ineligible aliens and members failing the
        # work requirements, and Mississippi keeps such a household
        # categorically eligible where "the remaining members are authorized
        # to receive TANF or SSI" (SNAP Manual, Volume V, 7850). TANF cash is
        # read for the whole unit (tanf and receives_tanf are unit-level), so
        # a unit with any TANF cash counts.
        person = spm_unit.members
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        excluded = person("is_snap_excluded_member", period)
        all_members_receive_ssi = spm_unit.any(~excluded) & spm_unit.all(
            receives_ssi | excluded
        )
        cash_or_ssi_eligible = (
            all_members_receive_ssi
            | (add(spm_unit, period, ["tanf"]) > 0)
            | spm_unit("receives_tanf", period)
        )
        exempts_cash_or_ssi = np.isin(
            state, p.eligibility.zero_benefit_denial_cash_ssi_exempt_states
        )
        larger_unit = (
            spm_unit("snap_unit_size", period) > p.min_allotment.maximum_household_size
        )
        screened = (
            denies & bbce & ~(cash_or_ssi_eligible & exempts_cash_or_ssi) & larger_unit
        )
        allotment = spm_unit("snap_allotment_before_eligibility", period)
        # Some states deny BBCE households only where 30 percent of net
        # income, before rounding up, exceeds the maximum allotment; a
        # household whose rounded 30 percent equals the maximum stays
        # eligible with no benefit. North Dakota's rule for households
        # categorically eligible through TANF cash or SSI denies at a zero
        # allotment.
        unrounded = (
            np.isin(state, p.eligibility.zero_benefit_denial_unrounded_states)
            & ~cash_or_ssi_eligible
        )
        net_income = spm_unit("snap_net_income", period)
        contribution = np.round(net_income * p.expected_contribution, 2)
        within_maximum = contribution <= spm_unit("snap_max_allotment", period)
        passes = where(unrounded, within_maximum, allotment > 0)
        # This is a participation screen, not the regular net-income test.
        return ~screened | passes
