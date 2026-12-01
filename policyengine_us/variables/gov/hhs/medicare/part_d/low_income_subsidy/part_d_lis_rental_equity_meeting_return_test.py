from policyengine_us.model_api import *


class part_d_lis_rental_equity_meeting_return_test(Variable):
    value_type = float
    entity = Person
    label = "Owned rental equity meeting the Extra Help return test"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Portion of owned equity that meets the six-percent test for each rental "
        "property. Report only equity included in part_d_lis_owned_real_estate_equity. "
        "The resource test applies the shared cap to the total qualifying equity."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3425"
