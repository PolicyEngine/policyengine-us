from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.tanf.va_tanf_unit_member import (
    on_ssi,
)


class va_up_tanf_eligibility(Variable):
    value_type = bool
    entity = SPMUnit
    label = "VA TANF-UP eligibility"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfx2fview/tanf/Chapter-700---TANF-UP-Unemployed-Parent-Program.pdf#page=2"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        disabled = person("is_disabled", period.this_year)
        # Chapter 700, 701.2 D: two parents who fail the immigration test stay in
        # a TANF-UP case. A parent on SSI doesn't count as able-bodied.
        able_bodied_adult = head_or_spouse & ~disabled & ~on_ssi(person, period)
        return spm_unit.sum(able_bodied_adult) > 1
