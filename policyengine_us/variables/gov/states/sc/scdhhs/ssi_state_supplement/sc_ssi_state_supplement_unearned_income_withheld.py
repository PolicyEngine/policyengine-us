from policyengine_us.model_api import *


class sc_ssi_state_supplement_unearned_income_withheld(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Recouped or garnished unearned income for South Carolina OSS"
    unit = USD
    reference = "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx"
    documentation = (
        "Enter recoupments and garnishments still included in the resident's "
        "reported non-SSI unearned income this month."
    )

    def formula(person, period, parameters):
        return 0
