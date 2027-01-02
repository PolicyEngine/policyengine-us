from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_meets_deprivation_requirement import (
    _is_able,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class nd_tanf_is_minor_caretakers_parent(Variable):
    value_type = bool
    entity = Person
    label = "Parent of a minor caretaker with a separate North Dakota TANF case"
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_25_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_30.htm",
    )

    def formula(person, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            return person.filled_array(False)
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        both = (first >= 0) & (second >= 0)
        if not np.any(both):
            return both

        home = person.spm_unit
        unit = home.reference_entity.members_entity_id
        caretaker = person("nd_tanf_is_caretaker", period)
        able = caretaker & _is_able(person, period, parameters)
        able &= ~person("nd_tanf_is_stepparent", period)
        child = ~caretaker & person("is_person_demographic_tanf_eligible", period)
        deprived = child & person("nd_tanf_meets_deprivation_requirement", period)
        p = parameters(period).gov.states.nd.dhs.tanf.income.deductions
        age_limit = p.student_earned_income_exclusion_age_limit - 1
        minor = (
            both
            & able[first]
            & able[second]
            & (unit[first] == unit)
            & (unit[second] == unit)
            & deprived
            & (person("age_in_month", period) < age_limit)
            & ~person("nd_tanf_ever_married", period)
            & (linked_child_count(person, year, deprived) > 0)
        )
        baby = ((first >= 0) & minor[first]) | ((second >= 0) & minor[second])
        parent = linked_child_count(person, year, minor) > 0
        # A single budget cannot represent two minor parents' separate cases.
        other = child & ~minor & ~baby & ~person("nd_tanf_is_left_out_child", period)
        single = (home.sum(minor) == 1) & home.any(baby & deprived)
        return parent & single & ~home.any(other | (caretaker & ~parent))
