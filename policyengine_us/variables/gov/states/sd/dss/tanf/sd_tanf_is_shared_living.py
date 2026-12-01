from policyengine_us.model_api import *


class sd_tanf_is_shared_living(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota TANF shared living arrangement"
    definition_period = MONTH
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A01.html"
    defined_for = StateCode.SD

    def formula_2009_12_21(spm_unit, period, parameters):
        year = period.this_year
        household = spm_unit.household
        person = spm_unit.members
        adult = person("is_adult", year)
        outside_adult = household.sum(adult) > spm_unit.sum(adult)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        has_ssi_recipient = household.any(receives_ssi)
        subsidized = household("is_in_public_housing", year) | spm_unit(
            "receives_housing_assistance", year
        )
        # Other contributions toward shelter costs can be reported with
        # an explicit shared living input.
        return ~household("is_homeless", year) & (
            outside_adult | has_ssi_recipient | subsidized
        )
