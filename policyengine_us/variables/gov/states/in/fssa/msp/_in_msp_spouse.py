from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def in_msp_spouse(person, period):
    """Indiana budgets spouses together only while both live in the community."""
    spouse = _ssi_spouse_index(person, period.this_year)
    setting = person("medicaid_ltss_setting", period)
    outside_community = (
        (setting == setting.possible_values.INSTITUTIONAL)
        | person("is_in_medicaid_facility", period)
        | person("ssi_lives_in_medical_treatment_facility", period)
        | person("in_msp_receives_hcbs_waiver", period)
    )
    return where(
        outside_community | msp_spouse_value(outside_community, spouse), -1, spouse
    )
