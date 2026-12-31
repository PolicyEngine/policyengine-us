from policyengine_us.model_api import *


class ms_tanf_receives_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF treats the person as an SSI recipient"
    documentation = (
        "True with a positive SSI amount or a report of SSI receipt. Mississippi "
        "leaves the person's needs and income out of the TANF case."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    # PDF pages 152, 193, 458
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=193"

    def formula(person, period, parameters):
        return (person("ssi", period) > 0) | person("receives_ssi", period)
