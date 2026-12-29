from policyengine_us.model_api import *


class pa_able_contributions_to_other_programs(Variable):
    value_type = float
    entity = Person
    label = "ABLE contributions to programs outside Pennsylvania"
    documentation = (
        "Part of this person's able_contributions_person paid to other states' "
        "ABLE programs. Zero treats all contributions as Pennsylvania ABLE."
    )
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/taxtypes/pit/documents/pa_able_qa.pdf#page=1"
