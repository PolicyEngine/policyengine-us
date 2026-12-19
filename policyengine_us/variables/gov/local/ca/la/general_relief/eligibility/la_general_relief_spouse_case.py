from policyengine_us.model_api import *


class la_general_relief_spouse_case(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Two-person spouse case for Los Angeles County General Relief"
    definition_period = MONTH
    defined_for = "in_la"
    # GR 44-203, Household Composition and Living Arrangement
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/emergency-aid/household-composition-and-living-arrangement.html"

    def formula(spm_unit, period, parameters):
        married = add(spm_unit, period, ["is_married"]) > 0
        eligible_people = add(
            spm_unit,
            period,
            ["la_general_relief_immigration_status_eligible_person"],
        )
        return married & (eligible_people == 2)
