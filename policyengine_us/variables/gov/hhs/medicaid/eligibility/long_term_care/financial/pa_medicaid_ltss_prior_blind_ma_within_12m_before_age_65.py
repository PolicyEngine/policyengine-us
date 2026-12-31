from policyengine_us.model_api import *


class pa_medicaid_ltss_prior_blind_ma_within_12m_before_age_65(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania Medicaid LTSS applicant received blind MA in at least one of the 12 months before age 65"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Month-scoped indicator under 55 Pa. Code § 181.132(5) that a blind "
        "Medicaid LTSS applicant age 65 or older received Medical Assistance "
        "benefits as a blind recipient in at least one of the 12 consecutive "
        "months prior to the month in which the applicant reached age 65, "
        "qualifying for continued Blind Work Expenses (BWE) after age 65. "
        "A monthly formula resets this input to False in unspecified months."
    )
    reference = "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.132.html"

    def formula(person, period, parameters):
        return False
