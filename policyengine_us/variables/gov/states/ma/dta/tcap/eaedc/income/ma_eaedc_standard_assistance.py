from policyengine_us.model_api import *


class ma_eaedc_standard_assistance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC standard assistance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=23",
        "https://www.mass.gov/lists/emergency-aid-to-the-elderly-disabled-and-children-eaedc-grant-calculation",
    )

    def formula(spm_unit, period, parameters):
        caregiver_application = spm_unit.any(
            spm_unit.members("ma_eaedc_caregiver_applicant", period)
        )
        individual = spm_unit.members("ma_eaedc_individual_applicant", period)
        one_person_unit = caregiver_application | (spm_unit.sum(individual) == 1)
        n = where(one_person_unit, 1, spm_unit("spm_unit_size", period))
        living_arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
        p1 = p.base[living_arrangement]
        pn = p.additional[living_arrangement]
        return p1 + pn * (n - 1)
