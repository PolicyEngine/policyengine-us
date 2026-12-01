from policyengine_us.model_api import *


class hi_tanf_maximum_benefit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF maximum benefit"
    unit = USD
    definition_period = MONTH
    reference = (
        # HAR §§ 17-678-3.01 and 17-678-5, PDF pages 7-8.
        "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7",
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=22",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        reduce = spm_unit("is_tanf_enrolled", period) & spm_unit(
            "hi_tanf_work_reduction_applies", period
        )
        return standard_of_assistance(spm_unit, period, parameters, reduce)


def standard_of_assistance(spm_unit, period, parameters, reduce):
    p = parameters(period).gov.states.hi.dhs.tanf.standard_of_assistance
    need = spm_unit("hi_tanf_standard_of_need", period).astype(np.float64)
    rate_percent = p.rate * 100
    remaining_percent = 100 - where(reduce, p.mandatory_work_reduction * 100, 0)
    return np.floor(need * rate_percent * remaining_percent / 10_000)
