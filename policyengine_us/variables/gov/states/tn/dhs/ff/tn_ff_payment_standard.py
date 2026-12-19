from policyengine_us.model_api import *


class tn_ff_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Tennessee Families First payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 24-27
        "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=24",
    )
    defined_for = StateCode.TN

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tn.dhs.ff.payment
        unit_size = spm_unit("spm_unit_size", period.this_year)
        capped_size = min_(unit_size, p.max_family_size)
        standard = p.standard_payment_amount[capped_size]

        age = spm_unit.members("age", period.this_year)
        adult = spm_unit.members("is_adult", period.this_year)
        meets_age = age >= p.dgpa.age_threshold
        # Adults in the SPM unit are potential caretakers.
        qualifies = spm_unit.any(meets_age) & ~spm_unit.any(adult & ~meets_age)
        supplement = p.dgpa.amount.calc(unit_size)
        return standard + where(qualifies, supplement, 0)
