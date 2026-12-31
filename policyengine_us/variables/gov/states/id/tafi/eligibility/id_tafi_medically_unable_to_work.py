from policyengine_us.model_api import *


class id_tafi_medically_unable_to_work(Variable):
    value_type = bool
    entity = Person
    label = "Medically unable to work for Idaho TAFI"
    definition_period = MONTH
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=10",
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )
