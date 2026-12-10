from policyengine_us.model_api import *


class wa_tps_has_qualifying_humanitarian_parole(Variable):
    value_type = bool
    entity = Person
    label = "Has TPS and ongoing humanitarian parole qualifying for WA TANF"
    definition_period = MONTH
    documentation = (
        "Report ongoing qualifying humanitarian parole when the primary "
        "immigration_status is TPS. Set to true only while the underlying "
        "parole qualifies the person for federally funded assistance."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-424-0001"
