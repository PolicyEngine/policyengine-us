from policyengine_us.model_api import *


class in_adjacent_state_locally_taxed_qualified_overtime(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana qualified overtime included in income taxed locally in an adjacent out-of-state county"
    documentation = (
        "Qualified overtime compensation (IRC section 225) included in "
        "in_adjacent_state_locally_taxed_income."
    )
    definition_period = YEAR
    unit = USD
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-32",
        "https://forms.in.gov/Download.aspx?id=17336#page=22",
    )
    defined_for = StateCode.IN
