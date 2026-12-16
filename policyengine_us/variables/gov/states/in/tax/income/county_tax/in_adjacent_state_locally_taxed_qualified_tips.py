from policyengine_us.model_api import *


class in_adjacent_state_locally_taxed_qualified_tips(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana qualified tips included in income taxed locally in an adjacent out-of-state county"
    documentation = (
        "Qualified tips (IRC section 224) included in "
        "in_adjacent_state_locally_taxed_income."
    )
    definition_period = YEAR
    unit = USD
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-31",
        "https://forms.in.gov/Download.aspx?id=17336#page=24",
    )
    defined_for = StateCode.IN
