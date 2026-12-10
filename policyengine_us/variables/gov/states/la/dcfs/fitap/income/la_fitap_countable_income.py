from policyengine_us.model_api import *


class la_fitap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Louisiana FITAP countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.doa.la.gov/media/oq1j3hys/67.docx"
    defined_for = StateCode.LA

    adds = [
        "la_fitap_earned_income_after_disregard",
        "tanf_gross_unearned_income",
    ]
    subtracts = "gov.states.la.dcfs.fitap.income.excluded_unearned_sources"
