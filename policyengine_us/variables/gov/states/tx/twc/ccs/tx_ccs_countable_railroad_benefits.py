from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class tx_ccs_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Railroad benefits counted by Texas Child Care Services"
    defined_for = StateCode.TX
    # PDF pages 71–72.
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/mtg22/commission-meeting-materials-09.13.22-item8-fr-ch809-child-care-services-twc.pdf#page=71"

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        school = (
            person("is_in_k12_school", year)
            | person("is_in_secondary_school", year)
            | person("is_full_time_college_student", year)
            | person("is_part_time_college_student", year)
        )
        parent_1, parent_2 = co_resident_parent_indices(person, year)
        child = (
            (age < 18)
            | person("is_tax_unit_dependent", year)
            | (parent_1 >= 0)
            | (parent_2 >= 0)
        )
        excluded = child & school & (age >= 14) & (age <= 19)
        railroad = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        return where(excluded, 0, railroad)
