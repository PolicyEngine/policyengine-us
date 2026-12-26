from policyengine_us.model_api import *


class snap_prorated_members_pay_all_bills(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP treats all bills as paid by the members with prorated income"
    documentation = (
        "In Texas a prorated member pays every housing and dependent care bill "
        "if no other household member has income. An ineligible student is not a "
        "household member, so a student's income doesn't change this. Cash "
        "assistance for the whole unit is income that other members share."
    )
    # Texas, A-1362.3
    reference = "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1360-determining-countable-income-special-household-situations"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.usda.snap.income
        state = spm_unit.household("state_code_str", period)
        listed = np.isin(state, p.ineligible_members.sole_income_member_pays_states)
        has_income = person("snap_own_income_person", period) > 0
        prorated = person("is_snap_prorated_income_member", period)
        others = ~prorated & ~person("is_snap_ineligible_student", period)
        unit_aid = add(spm_unit, period, p.sources.unearned_spm_unit) > 0
        return (
            listed
            & spm_unit.any(prorated & has_income)
            & ~spm_unit.any(others & has_income)
            & ~unit_aid
        )
