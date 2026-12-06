from policyengine_us.model_api import *


class ok_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=26"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.benefit
        unit_size = spm_unit("spm_unit_size", period)
        return p.payment_standard.calc(unit_size)

    def formula_2023_12_01(spm_unit, period, parameters):
        p = parameters(period).gov
        benefit = p.states.ok.dhs.tanf.benefit
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        unit_size = spm_unit("spm_unit_size", period) - spm_unit.sum(~member)

        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        is_student = person("is_in_secondary_school", period)
        is_adult = person("age", period.this_year) >= where(
            is_student, age_limit.student, age_limit.non_student
        )
        has_adult = spm_unit.any(member & is_adult)
        return where(
            has_adult,
            benefit.payment_standard.calc(unit_size),
            benefit.child_only_payment_standard.calc(unit_size),
        )
