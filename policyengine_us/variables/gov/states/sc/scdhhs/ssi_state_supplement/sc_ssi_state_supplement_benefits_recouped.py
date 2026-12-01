from policyengine_us.model_api import *


class sc_ssi_state_supplement_benefits_recouped(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "SSI, Social Security, or VA benefits recouped for South Carolina OSS"
    reference = "https://img1.scdhhs.gov/mppm/SCMPPM/Chapter_403.docx"
    documentation = (
        "Whether the resident's SSI, Social Security, or VA benefits are being "
        "recouped this month. Enter SSI as the amount received after recoupment."
    )

    def formula(person, period, parameters):
        return False
