from policyengine_us.model_api import *


class ssi(Variable):
    value_type = float
    entity = Person
    label = "SSI"
    documentation = "Supplemental Security Income"
    unit = USD
    definition_period = MONTH
    reference = "https://uscode.house.gov/us/usc/t42/s1382/"
    defined_for = "takes_up_ssi_if_eligible"

    def formula(person, period, parameters):
        replaced = person.spm_unit("ny_safety_net_assistance_replaces_ssi", period)
        return where(replaced, 0, person("ssi_if_takes_up", period))
