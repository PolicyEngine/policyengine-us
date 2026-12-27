from policyengine_us.model_api import *


class pa_medicaid_ltss_prior_disability_medicaid_before_age_65(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania prior disability-category Medicaid before age 65"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates that a disabled Pennsylvania Medicaid applicant age 65 or "
        "older received disability-category Medical Assistance in at least "
        "one of the 12 consecutive months before the month of turning 65, or "
        "should have been determined eligible for disability-category MA in "
        "at least one of the 24 consecutive months before turning 65 and was "
        "erroneously denied (55 Pa. Code § 181.132(3)). Qualifies a nonblind "
        "disabled PA applicant age 65+ for the impairment-related work "
        "expense (IRWE) deduction."
    )
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.132.html",
    )
