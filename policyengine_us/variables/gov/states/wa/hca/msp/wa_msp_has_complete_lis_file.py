from policyengine_us.model_api import *


class wa_msp_has_complete_lis_file(Variable):
    value_type = bool
    entity = Person
    label = "Washington received complete SSA Extra Help data for this MSP applicant"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=182-517-0100"
    documentation = (
        "Set true only for a person whose SSA application file supplies both "
        "household size and countable income for this month's determination. "
        "A reported zero income qualifies as a known amount."
    )

    def formula(person, period, parameters):
        return False
