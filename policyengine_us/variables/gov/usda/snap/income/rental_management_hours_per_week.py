from policyengine_us.model_api import *


class rental_management_hours_per_week(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Average weekly hours managing rental property"
    documentation = (
        "Report on the rent recipient the average hours per week that one "
        "household member manages the property. For mixed properties, enter "
        "only the corresponding net rent in managed_rental_income."
    )
    unit = "hour"
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(ii)"
