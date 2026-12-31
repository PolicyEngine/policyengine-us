from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class nj_wfnj_no_qualifying_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Confirmed absence of a qualifying caretaker for New Jersey WFNJ"
    definition_period = YEAR
    defined_for = StateCode.NJ
    default_value = False
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=48"
    documentation = """
    Enter true on the child only when the applicant confirms that no parent
    or caretaker relative qualifies under N.J.A.C. 10:90-2.7(a)1. False
    means unconfirmed. A false tax relationship alone can describe a cousin.
    """


class nj_wfnj_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Jersey WFNJ eligible"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=48",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-1",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-90-3-20",
    )

    def formula(spm_unit, period, parameters):
        income_eligible = spm_unit("nj_wfnj_income_eligible", period)
        resources_eligible = spm_unit("nj_wfnj_resources_eligible", period)
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        has_eligible_member = spm_unit("nj_wfnj_eligible_unit_size", period) > 0
        # N.J.A.C. 10:90-2.7(a)1: a part-time student of 18 who is left out isn't a child
        # for whom the others can get the grant.
        person = spm_unit.members
        settled = person.spm_unit("nj_wfnj_family_settled", period)
        # A pregnancy outside the unit cannot qualify the family either.
        student = person("nj_wfnj_part_time_student", period)
        other = person("nj_wfnj_other_adult", period)
        left_out = (student | other) & settled
        meets = person("is_person_demographic_tanf_eligible", period)
        only_left_out = spm_unit.any(left_out) & ~spm_unit.any(meets & ~left_out)
        # 2.7(a)1: only the child, filer and optional spouse share both
        # home and return. Other relatives or conflicting care leave the
        # previous determination in place.
        year = period.this_year
        child = person("nj_wfnj_dependent_child", period)
        confirmed = (
            child
            & person("is_tax_unit_dependent", year)
            & ~person("is_related_to_head_or_spouse", year)
            & person("nj_wfnj_no_qualifying_caretaker", year)
        )
        size = person.spm_unit.nb_persons()
        same_home = person.household.nb_persons() == size
        same_return = person.tax_unit.nb_persons() == size
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        household = person.household.reference_entity.members_entity_id
        care = (
            (child & has_parent_ids(person, year))
            | person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | person("is_grandparent_raising_grandchild", year)
            | person("parent_provides_over_half_of_support", year)
        )
        no_caretaker = (
            spm_unit.any(confirmed & same_home & same_return)
            & (spm_unit.sum(child) == 1)
            & (spm_unit.nb_persons() <= 3)
            & (spm_unit.min(tax_unit) == spm_unit.max(tax_unit))
            & (spm_unit.min(household) == spm_unit.max(household))
            & (spm_unit.sum(person("is_tax_unit_head", year) & ~child) == 1)
            & ~spm_unit.any(~child & ~person("is_tax_unit_head_or_spouse", year))
            & ~spm_unit.any(care | person("is_pregnant", period) | (meets & ~child))
        )
        return (
            income_eligible
            & resources_eligible
            & demographic_eligible
            & has_eligible_member
            & ~only_left_out
            & ~no_caretaker
        )
