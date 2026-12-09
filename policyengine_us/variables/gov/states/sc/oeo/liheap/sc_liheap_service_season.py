from policyengine_us.model_api import *


class SCLIHEAPServiceSeason(Enum):
    HEATING = "Heating season"
    COOLING = "Cooling season"


class sc_liheap_service_season(Variable):
    value_type = Enum
    possible_values = SCLIHEAPServiceSeason
    default_value = SCLIHEAPServiceSeason.HEATING
    entity = SPMUnit
    label = "South Carolina LIHEAP season in which the household takes its one service"
    documentation = (
        "The nonemergency season in which the household applies for its one "
        "LIHEAP service of the program year: the heating season (October 1 to "
        "April 30) or the cooling season (May 1 to September 30). The FY2027 "
        "plan allows one service a year and does not assign it to either "
        "season. Used only when the program year allows one service."
    )
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = (
        # PDF pages 4,26
        "https://liheapch.acf.gov/docs/2027/state-plans/SC_Plan_2027.pdf#page=4",
    )
