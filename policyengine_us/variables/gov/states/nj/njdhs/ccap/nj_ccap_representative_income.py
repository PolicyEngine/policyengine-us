from policyengine_us.model_api import *


class nj_ccap_representative_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Representative monthly income for New Jersey CCAP"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NJ
    reference = "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=26"

    def formula(spm_unit, period, parameters):
        reported = spm_unit("nj_ccap_reported_representative_income", period)
        countable = spm_unit("nj_ccap_countable_income", period)
        income = where(reported >= 0, reported, countable)
        enrolled = spm_unit("nj_ccap_enrolled", period)
        if not enrolled.any():
            return income

        # The plan excludes temporary increases without prescribing a window.
        # Infer an isolated spike only with a matching baseline on both sides
        # during continuous enrollment. Zero can mean missing history.
        before, after = period.offset(-1), period.offset(1)
        continuous = (
            (reported < 0)
            & enrolled
            & spm_unit("nj_ccap_enrolled", before)
            & spm_unit("nj_ccap_enrolled", after)
        )
        if not continuous.any():
            return income
        previous = spm_unit("nj_ccap_countable_income", before)
        following = spm_unit("nj_ccap_countable_income", after)
        isolated = (
            continuous & (previous > 0) & (previous == following) & (previous < income)
        )
        return where(isolated, previous, income)
