from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)


def ri_msp_separate_budget(person, period, spouse):
    # 210-RICR-40-05-1 § 1.11.2(A)(2)(b). The residential care exception
    # applies to both spouses without a requirement to receive LTSS.
    care = person("ri_msp_in_qualifying_residential_care", period)
    ltss = person("ri_msp_receives_ongoing_medicaid_ltss", period)
    return care | msp_spouse_value(care | ltss, spouse)
