from policyengine_us.model_api import *


class ma_eaedc_net_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC net income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=24",
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=28",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        applicant = person("ma_eaedc_individual_applicant", period)
        sole_applicant = spm_unit.sum(applicant) == 1
        own_income = person("ma_eaedc_caregiver_case_countable_income", period)
        deemed_income = person("ma_eaedc_spousal_deemed_income", period)
        individual_income = spm_unit.sum(
            where(applicant, own_income + deemed_income, 0)
        )
        spm_income = add(
            spm_unit,
            period,
            ["ma_tcap_gross_unearned_income", "ma_eaedc_countable_earned_income"],
        )
        return where(sole_applicant, individual_income, spm_income)
