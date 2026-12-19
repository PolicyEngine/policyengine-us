from policyengine_us.model_api import *


class id_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Idaho UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/"

    def formula(person, period, parameters):
        return person("id_ui_weekly_benefit_amount", period) * person(
            "id_ui_max_weeks", period
        )
