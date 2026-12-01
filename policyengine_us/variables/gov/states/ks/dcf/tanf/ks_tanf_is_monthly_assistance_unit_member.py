from policyengine_us.model_api import *


class ks_tanf_is_monthly_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Kansas TANF monthly assistance unit member"
    definition_period = MONTH
    default_value = True
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/KEESM/Robo07-23/Robo_07_01_23/keesm4113.htm#4113",
        "https://content.dcf.ks.gov/ees/KEESM/Robo07-23/Robo_07_01_23/keesm9121.htm#9121.1",
    )

    def formula(person, period, parameters):
        return person("ks_tanf_is_assistance_unit_member", period.this_year)

    def formula_2023_07_01(person, period, parameters):
        is_ssi_recipient = (person("ssi", period) > 0) | person("receives_ssi", period)
        return ~is_ssi_recipient
