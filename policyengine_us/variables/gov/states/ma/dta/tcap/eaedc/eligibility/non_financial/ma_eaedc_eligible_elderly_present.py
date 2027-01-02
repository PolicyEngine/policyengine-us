from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_reached,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    tafdc_comes_first,
)


class ma_eaedc_eligible_elderly_present(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible elderly present for the Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        # 106 CMR 703.600.
        "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download",
        "https://dtapolicyguide.qa.eohhs.mass.gov/EAEDC/Gen_NonFinancial_Req/Temp_MA.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        person = spm_unit.members
        member = person("ma_eaedc_assistance_unit_member", period)
        age = person("age_in_month", period)
        is_ssi_eligible = person("is_ssi_eligible", period)
        elderly = (age >= p.elderly) & ssi_age_reached(person, period, parameters)
        # Before the January 2022 standards retain the filer restriction.
        if period.start < (2022, 1, 1):
            elderly &= person("is_tax_unit_head_or_spouse", period.this_year)
        # The default unit is the whole home, so a parent who does not apply can
        # still be a member.
        applies = member & ~tafdc_comes_first(person, period)

        incarcerated = person("is_incarcerated", period)
        return spm_unit.any(applies & elderly & ~is_ssi_eligible & ~incarcerated)
