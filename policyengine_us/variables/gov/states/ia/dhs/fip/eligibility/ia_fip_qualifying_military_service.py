from policyengine_us.model_api import *


class ia_fip_qualifying_military_service(Variable):
    value_type = bool
    entity = Person
    label = (
        "Military service that exempts a qualified noncitizen from the Iowa FIP wait"
    )
    definition_period = MONTH
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=9"
    )
    documentation = (
        "Qualifying service is active duty other than training, or an honorable "
        "discharge unrelated to alienage. The shared military and veteran "
        "indicators approximate these facts when no Iowa-specific input is supplied. "
        "Set this to false for active duty only for training or a discharge "
        "that doesn't qualify. Once supplied for one person, it must be "
        "supplied for everyone whose service qualifies."
    )

    def formula(person, period, parameters):
        year = period.this_year
        return person("is_military", year) | person("is_veteran", year)
