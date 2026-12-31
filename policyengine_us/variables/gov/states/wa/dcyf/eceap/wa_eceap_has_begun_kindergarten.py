from policyengine_us.model_api import *


class wa_eceap_has_begun_kindergarten(Variable):
    value_type = bool
    entity = Person
    label = "Has begun kindergarten for Washington ECEAP"
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    reference = "https://app.leg.wa.gov/WAC/default.aspx?cite=110-425-0080"
