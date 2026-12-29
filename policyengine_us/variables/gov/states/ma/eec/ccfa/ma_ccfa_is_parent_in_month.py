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
        "An entered annual roster holds for that family alone. Other families "
        "use the counts in effect each month. A matching new link or status "
        "dates an arrival when a known parent's family reports a change from "
        "zero. A first positive report alone can cover the year."
    )
    # PDF pages 4-5
    reference = "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4"

    def formula(person, period, parameters):
        year = period.this_year
        calculate = child_count_changes(person, year)
        annual = person("ma_ccfa_is_parent", year)
        if not np.any(calculate):
            return annual
        return where(calculate, counted_parents(person, year, period.start), annual)
