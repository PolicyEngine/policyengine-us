from policyengine_us.model_api import *


class ia_fip_nonexempt_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Iowa FIP nonexempt unearned income by person"
    unit = USD
    definition_period = MONTH
    defined_for = "ia_fip_income_included"
    reference = "https://hhs.iowa.gov/media/3970/download#page=7"

    adds = ["tanf_gross_unearned_income"]
