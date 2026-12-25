from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class nj_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for New Jersey CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/Income_Eligibility_Schedule.pdf#page=1",
        "https://bergencountynj.gov/wp-content/uploads/2025/04/NJ-Child-Care-Assistance-Program-English-Application-4-25.pdf#page=1",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.21#p-98.21(a)(1)(i)",
        "https://uscode.house.gov/us/usc/t42/s9858n/#4-B",
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=24",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.ccap.income
        countable_income = spm_unit("nj_ccap_representative_income", period)
        if period.start.month < p.entry_schedule_start_month:
            year = period.this_year
            size = spm_unit("spm_unit_size", year)
            state_group = spm_unit.household("state_group_str", year)
            previous_guideline = fpg(size, state_group, year, parameters, year_lag=1)
            # Match the precision of monthly countable income at the limit.
            monthly_fpg = previous_guideline.astype(np.float32) / MONTHS_IN_YEAR
        else:
            monthly_fpg = spm_unit("spm_unit_fpg", period)
        initial_limit = monthly_fpg * p.fpl_rate.initial_eligibility
        enrolled = spm_unit("nj_ccap_enrolled", period)
        exit_limit = spm_unit("nj_ccap_smi", period)
        income_limit = where(enrolled, exit_limit, min_(initial_limit, exit_limit))
        # Separately converted monthly income streams can sum one float32
        # step above the same total converted as an income limit.
        return countable_income <= np.nextafter(income_limit, np.float32(np.inf))
