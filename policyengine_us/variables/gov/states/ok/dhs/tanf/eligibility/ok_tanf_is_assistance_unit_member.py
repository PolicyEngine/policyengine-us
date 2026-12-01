from policyengine_us.model_api import *


class ok_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma TANF assistance unit member"
    definition_period = MONTH
    default_value = True
    documentation = (
        "Defaults to SPM unit membership. Beginning in January 2026, "
        "when Oklahoma SSP amounts are modeled, excludes SSP recipients."
    )
    reference = "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=564"
    defined_for = StateCode.OK

    def formula_2026_01_01(person, period, parameters):
        return person("ok_ssp", period) <= 0
