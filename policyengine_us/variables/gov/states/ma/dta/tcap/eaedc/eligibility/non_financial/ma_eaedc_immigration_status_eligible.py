from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.eligibility.non_financial.ma_eaedc_individual_applicant import (
    individual_applicants,
)


class ma_eaedc_immigration_status_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the Massachusetts EAEDC based on immigration status"
    definition_period = MONTH
    reference = "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=53"
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        immigration_status = person("immigration_status", period.this_year)
        is_undocumented = (
            immigration_status == immigration_status.possible_values.UNDOCUMENTED
        )
        applicant = individual_applicants(person, period)
        eligible_applicant = person("ma_eaedc_individual_applicant", period)
        return where(
            spm_unit.any(applicant),
            spm_unit.any(eligible_applicant),
            spm_unit.any(head_or_spouse & ~is_undocumented),
        )
