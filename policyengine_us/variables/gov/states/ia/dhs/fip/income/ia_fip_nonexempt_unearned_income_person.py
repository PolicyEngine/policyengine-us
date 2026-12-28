from policyengine_us.model_api import *


class ia_fip_nonexempt_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Iowa FIP nonexempt unearned income by person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        # PDF pages 17-18, 25
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=17",
        "https://hhs.iowa.gov/media/3970/download#page=7",
    )

    adds = "gov.states.ia.dhs.fip.income.unearned"
