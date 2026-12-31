from policyengine_us.model_api import *


class ia_firsthome_iowa_beneficiaries(Variable):
    value_type = int
    entity = Person
    label = "Number of FirstHome Iowa account beneficiaries"
    definition_period = YEAR
    defined_for = StateCode.IA
    documentation = (
        "Number of beneficiaries of the FirstHome Iowa accounts to which this "
        "person contributed as a participant during the tax year."
    )
    # PDF pages 6-7
    reference = "https://www.legis.iowa.gov/docs/acts/2026/CH1115.pdf#page=6"
