from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class nj_ccap_smi(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey CCAP 85% State Median Income exit threshold"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/Income_Eligibility_Schedule.pdf#page=1",
        "https://www.childcarenj.gov/Parents/CCAP/ImportantInfo",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.20#p-98.20(a)(2)(i)",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.21#p-98.21(a)(1)(i)",
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=35",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.ccap.income
        size = spm_unit("spm_unit_size", period.this_year)
        table = p.exit_limit
        if table.amount.thresholds:
            extra_members = max_(size - table.amount.thresholds[-1], 0)
            annual_limit = (
                table.amount.calc(size) + extra_members * table.additional_person
            )
            return annual_limit / MONTHS_IN_YEAR

        # Use the federal estimate only when no state schedule is available.
        year = period.start.year
        month = period.start.month
        if month >= 10:
            instant_str = f"{year}-10-01"
        else:
            instant_str = f"{year - 1}-10-01"
        state = spm_unit.household("state_code_str", period.this_year)
        annual_smi = smi(size, state, instant_str, parameters)
        return annual_smi * p.fpl_rate.smi_exit / MONTHS_IN_YEAR
