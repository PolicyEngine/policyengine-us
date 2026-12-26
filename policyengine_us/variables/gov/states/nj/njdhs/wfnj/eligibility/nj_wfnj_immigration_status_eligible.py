from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    presumed_parents,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class nj_wfnj_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "New Jersey WFNJ immigration status eligibility"
    definition_period = MONTH
    defined_for = StateCode.NJ
    documentation = """
    Permanent residents, people paroled for a year or more and conditional
    entrants wait five years. Service members, veterans, and their spouses and
    unmarried dependent children don't wait. The rule asks for active duty or
    an honorable discharge, which is_military and is_veteran don't record. A
    child is theirs as their tax dependent or by parent ids. A child without
    ids whom nobody in the home claims counts as the child of the parents in
    their SPM unit, but not of a grandparent entered as raising them.
    """
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=59"  # N.J.A.C. 10:90-2.10

    def formula(person, period, parameters):
        year = period.this_year
        status = person("immigration_status", year).decode_to_str()
        subject_to_bar = np.isin(
            status,
            ["LEGAL_PERMANENT_RESIDENT", "PAROLED_ONE_YEAR", "CONDITIONAL_ENTRANT"],
        )
        bar_years = parameters(period).gov.hhs.tanf.five_year_bar_years
        past_bar = person("nj_wfnj_years_since_us_entry", period) >= bar_years

        served = person("is_military", year) | person("is_veteran", year)
        unmarried = person.marital_unit.nb_persons() == 1
        served_or_spouse = person.marital_unit.any(served)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        claimed = person("is_tax_unit_dependent", year)
        their_child = claimed & person.tax_unit.any(head_or_spouse & served)

        young = person("nj_wfnj_dependent_child", period)
        for parent in co_resident_parent_indices(person, year):
            named = young & (parent >= 0) & served_or_spouse[parent]
            their_child = their_child | named
        home = person.household.reference_entity.members_entity_id
        claimant_home = person.tax_unit.max(where(head_or_spouse, home, -1))
        unknown = ~has_parent_ids(person, year) & ~(claimed & (claimant_home == home))
        grandparent = person.marital_unit.any(
            person("is_grandparent_raising_grandchild", year)
        )
        presumed = presumed_parents(person, year) & served_or_spouse & ~grandparent
        their_child = their_child | (young & unknown & person.spm_unit.any(presumed))
        dependent_child = unmarried & their_child
        exempt = served_or_spouse | dependent_child

        # An entry of false for the federal flag also leaves a person out.
        qualified = person("is_citizen_or_legal_immigrant", year)
        return qualified & (~subject_to_bar | past_bar | exempt)
