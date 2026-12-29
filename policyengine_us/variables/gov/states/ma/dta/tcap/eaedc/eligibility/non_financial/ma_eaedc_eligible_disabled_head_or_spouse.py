from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    tafdc_comes_first,
)


class ma_eaedc_eligible_disabled_head_or_spouse(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Disabled head or spouse present for Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        # 106 CMR 703.191.
        "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download",
        "https://dtapolicyguide.qa.eohhs.mass.gov/EAEDC/Gen_NonFinancial_Req/Temp_MA.htm",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ma_eaedc_assistance_unit_member", period)
        is_disabled = person("is_disabled", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        ssi_eligible = person("is_ssi_eligible", period)
        incarcerated = person("is_incarcerated", period)
        # The default unit is the whole home, so a parent who does not apply can
        # still be a member.
        applies = member & ~tafdc_comes_first(person, period)
        return spm_unit.any(
            applies & is_disabled & head_or_spouse & ~ssi_eligible & ~incarcerated
        )
