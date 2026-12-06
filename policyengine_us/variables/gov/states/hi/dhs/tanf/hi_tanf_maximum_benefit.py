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
        p = parameters(period).gov.states.hi.dhs.tanf

        son = spm_unit("hi_tanf_standard_of_need", period)

        # Standard of Assistance (SOA) = SON × the standard-of-assistance
        # rate (48% per HI TANF State Plan 11.1; raised to 62% effective
        # March 1, 2025 per the DHS BESSD § 346-51.5 HRS report).
        soa = son * p.standard_of_assistance.rate

        # The comparison standard assumes an established work-eligible unit.
        reduced_soa = soa * (1 - p.standard_of_assistance.mandatory_work_reduction)
        return np.floor(np.round(reduced_soa, 2))
