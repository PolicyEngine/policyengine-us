from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_is_parent import (
    child_count_changes,
    counted_parents,
)


class ma_ccfa_is_parent_in_month(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts CCFA parent of an applying child this month"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "The yearly ma_ccfa_is_parent, unless somebody's child count starts in a "
        "later month of the year, as when a second parent moves in or out. Such a "
        "count decides from its month on, and an earlier one holds until then."
    )
    # PDF pages 4-5
    reference = "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4"

    def formula(person, period, parameters):
        year = period.this_year
        if not child_count_changes(person, year):
            return person("ma_ccfa_is_parent", year)
        return counted_parents(person, year, period.start)
