from policyengine_us.model_api import *


class co_conservation_easement_addback(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado conservation easement deduction already added back"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    documentation = (
        "The portion of co_other_additions required by C.R.S. 39-22-104(3)(g) "
        "for a charitable contribution of real property for conservation. "
        "Include this amount in the full co_other_additions total as well."
    )
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12217&fileName=1%20CCR%20201-2#page=10"
