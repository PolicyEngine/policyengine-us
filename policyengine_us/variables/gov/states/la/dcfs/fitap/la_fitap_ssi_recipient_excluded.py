from policyengine_us.model_api import *


class la_fitap_ssi_recipient_excluded(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from Louisiana FITAP filing unit due to SSI receipt"
    definition_period = MONTH
    reference = (
        "https://www.doa.la.gov/media/owxdvnsb/0002.pdf#page=174",
        # LAC 67:III.1203(A), printed page 15.
        "https://www.doa.la.gov/media/oq1j3hys/67.docx",
    )
    defined_for = StateCode.LA

    def formula_2000_02_20(person, period, parameters):
        return person("ssi", period) > 0
