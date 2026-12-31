from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_spouse_value,
)


def ri_msp_separate_budget(person, period, spouse):
    # 210-RICR-40-05-1 § 1.11.2(A)(2)(b) gives each spouse an individual budget
    # once either receives ongoing Medicaid long-term care, and when both live
    # in residential care. The rule also requires both to have Community
    # Medicaid and the home to serve four or more people, which the model does
    # not check.
    setting = person("medicaid_ltss_setting", period)
    settings = setting.possible_values
    long_term_care = person("is_in_medicaid_facility", period) | (
        ((setting == settings.INSTITUTIONAL) | (setting == settings.HCBS))
        & person("receives_medicaid_long_term_care_services", period.this_year)
    )
    residential_care = person("is_in_residential_care_facility", period)
    return (
        long_term_care
        | msp_spouse_value(long_term_care, spouse)
        | (residential_care & msp_spouse_value(residential_care, spouse))
    )
