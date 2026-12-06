from policyengine_us.model_api import *


class sc_ssi_state_supplement_ssi_application_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Applied for SSI this month for South Carolina OSS"
    reference = "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx"
    documentation = "Whether this is the resident's month of application for SSI."

    def formula(person, period, parameters):
        return False
