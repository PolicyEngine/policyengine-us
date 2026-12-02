from policyengine_us.model_api import *


class ga_power_iqd_countable_income(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    label = "Georgia Power IQD countable income"
    unit = USD
    reference = (
        "https://www.georgiapower.com/content/dam/georgia-power/pdfs/tariffs/iqd.pdf",
        "https://psc.ga.gov/search/facts-document/?documentId=216707",
    )
    defined_for = StateCode.GA

    adds = "gov.states.ga.psc.iqd.eligibility.income_sources"
