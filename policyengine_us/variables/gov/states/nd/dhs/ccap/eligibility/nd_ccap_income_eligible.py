from policyengine_us.model_api import *


class nd_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "North Dakota CCAP income eligible"
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40028/Content/Archive%20Documents/2021%20-%20ML%203605/Copy%20of%20400_28_45_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40028/Content/Archive%20Documents/2023/ML%203768/400_28_45_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_25_15.htm",
        "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_20_40.htm",
        "https://www.nd.gov/dhs/policymanuals/40028/Content/ML/2026/CCAP%20Release%2026.3%20Effective%20October.1.2026.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("nd_ccap_ordinary_income_eligible", period)

    def formula_2011_10_01(spm_unit, period, parameters):
        eligible = spm_unit("nd_ccap_ordinary_income_eligible", period)
        diversion = spm_unit("nd_ccap_diversion_in_period", period)
        copay_exception = spm_unit("nd_ccap_tanf_copay_exception", period)
        waived_care_only = spm_unit("nd_ccap_diversion_waived_care_only", period)
        return eligible | (diversion & ~copay_exception) | waived_care_only
