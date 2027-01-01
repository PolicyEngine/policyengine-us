from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    annual_entry,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_minor_maintains_home import (
    me_tanf_minor_maintains_home,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


class me_tanf_child_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maine TANF child-only assistance unit"
    definition_period = MONTH
    # Sections C.1 and E.2 of the federal SSI manual
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500830404BOS",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=31",
    )
    defined_for = StateCode.ME

    # The earlier rows are available for an expressly supplied child-only
    # unit. Automatic group and caretaker determination starts in October 2019.
    def formula_2019_10_01(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        member = person("me_tanf_is_assistance_unit_member", period)
        child = person("me_tanf_is_dependent_child", period)
        # Rule 124A II A(1). An identified parent of 18 or older is a
        # caretaker even while attending secondary school full time.
        parent = is_parent_of_child_in_spm_unit(person, year, child)
        adult_age = person("age_in_month", period) >= limit.non_student
        adult = ~child | (parent & adult_age)
        # II E(3)(b). An excluded adult is the caretaker. Without one,
        # a minor who maintains the home can be the caretaker.
        name = "me_tanf_minor_maintains_home"
        maintains = person(name, year)
        supplied = annual_entry(person, name, year)
        if np.any(supplied) and not np.all(supplied):
            # A partial input fills the remaining rows with False in Core.
            inferred = me_tanf_minor_maintains_home.formula(person, year, parameters)
            maintains = where(person.household.any(supplied), maintains, inferred)
        minor_caretaker = person("is_tax_unit_head_or_spouse", year) | maintains
        return (
            spm_unit.any(member)
            & ~spm_unit.any(adult & member)
            & (spm_unit.any(adult & ~member) | ~spm_unit.any(minor_caretaker & member))
        )
