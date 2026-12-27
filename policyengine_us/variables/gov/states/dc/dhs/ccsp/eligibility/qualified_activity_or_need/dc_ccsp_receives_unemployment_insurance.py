from policyengine_us.model_api import *


class dc_ccsp_receives_unemployment_insurance(Variable):
    value_type = bool
    entity = Person
    label = "Currently receiving unemployment insurance benefits from DC"
    definition_period = MONTH
    defined_for = StateCode.DC
    documentation = (
        "Whether the person has verified receipt of unemployment insurance "
        "from the DC Department of Employment Services in this month."
    )
    reference = (
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=21",
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/CCDF%20FFY%202025-2027%20For%20District%20of%20Columbia.pdf#page=44",
    )

    def formula(person, period, parameters):
        return person.filled_array(False)
