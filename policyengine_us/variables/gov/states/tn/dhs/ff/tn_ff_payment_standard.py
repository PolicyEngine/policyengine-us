from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tn.dhs.ff._assistance_unit import (
    assistance_unit_size,
    is_caretaker,
    receives_ssi,
)


class tn_ff_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Tennessee Families First payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.tn.gov/content/dam/tn/human-services/documents/23.18%20Families%20First%20Authorization%20And%20Case%20Management.pdf#page=4",
        # PDF pages 24-27
        "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=24",
    )
    defined_for = StateCode.TN

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tn.dhs.ff.payment
        unit_size = assistance_unit_size(spm_unit, period)
        capped_size = min_(unit_size, p.max_family_size)
        standard = p.standard_payment_amount[capped_size]

        age = spm_unit.members("age", period.this_year)
        caretaker = spm_unit.members("tn_ff_is_included_caretaker", period)
        meets_age = age >= p.dgpa.age_threshold
        has_caretaker = spm_unit.any(caretaker)
        older_caretakers = has_caretaker & ~spm_unit.any(caretaker & ~meets_age)
        ssi_caretaker = is_caretaker(
            spm_unit.members, period, parameters
        ) & receives_ssi(spm_unit.members, period)
        child_only = ~has_caretaker & spm_unit.any(ssi_caretaker)
        qualifies = older_caretakers | child_only
        supplement = p.dgpa.amount.calc(unit_size)
        return standard + where(qualifies, supplement, 0)
