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
        applicant = person("ma_eaedc_caregiver_applicant", period)
        # A spouse can contribute deemed income under 106 CMR 704.335.
        sole_caregiver_without_spouse = spm_unit.any(
            applicant & (person.marital_unit.nb_persons() == 1)
        )
        caregiver_income = spm_unit.sum(
            where(
                applicant,
                person("ma_eaedc_caregiver_case_countable_income", period),
                0,
            )
        )
        spm_income = add(
            spm_unit,
            period,
            ["ma_tcap_gross_unearned_income", "ma_eaedc_countable_earned_income"],
        )
        return where(sole_caregiver_without_spouse, caregiver_income, spm_income)
