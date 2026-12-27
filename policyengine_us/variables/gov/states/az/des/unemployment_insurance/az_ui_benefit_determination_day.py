from policyengine_us.model_api import *


class az_ui_benefit_determination_day(Variable):
    """Day of the calendar year used to determine the benefit award.

    Supply 1 for January 1, 2 for January 2, and so on. Zero also selects
    January 1. This is a direct input because PolicyEngine cannot derive the
    date of a benefit determination or redetermination from annual data.
    """

    value_type = int
    entity = Person
    label = "Arizona UI benefit determination day of year"
    unit = "day"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/23/00780.htm",
        "https://des.az.gov/sites/default/files/legacy/dl/UIB-1240A.pdf#page=10",
    )
