from policyengine_us.model_api import *


class co_qualifying_conservation_addback(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado qualifying conservation deduction already added back"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    documentation = (
        "Enter the part of the federal itemized deduction for conservation "
        "that qualifies for the offset and is already included in "
        "co_other_additions on 2025 DR 0104 line 9. Include the full line "
        "amount in co_other_additions."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12217&fileName=1%20CCR%20201-2#page=10",
        "https://tax.colorado.gov/sites/tax/files/documents/Book104_2025.pdf#page=9",
    )
