from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


def _other_parent_active(person, period, active):
    """Whether another parent of the same family is in an approved activity.

    The other parent is a spouse on the same or a separate return, or somebody
    whom an eligible child names as a parent beside this person. Another adult
    at home, such as a grandparent or an aunt, is not one.
    """
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    active_filer = filer & active
    beside = filer & (person.tax_unit.sum(active_filer) - active_filer > 0)
    child = person("wi_shares_eligible_child", period)
    units = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    # Spouses in two homes can't excuse each other: the child lives with one.
    filers = person.tax_unit.sum(filer)
    beside &= person.tax_unit.sum(filer * units) == filers * units
    # Without entered roles, the model takes the two oldest adults of a return
    # for a couple. Separate marital units say that they aren't married. Nor
    # does a pair built from ages alone count if the children name one of the two.
    spouse = "is_tax_unit_spouse"
    entered = person.tax_unit("tax_unit_roles_supplied", year) | person.tax_unit.any(
        reported(person, spouse, year) & person(spouse, year)
    )
    marriages = person.marital_unit.reference_entity.members_entity_id
    apart = person.tax_unit.sum(filer * marriages) != filers * marriages
    named = filer & (linked_child_count(person, year, child) > 0)
    one_named = person.tax_unit.any(named) & person.tax_unit.any(filer & ~named)
    guessed = person.marital_unit("is_couple_inferred_from_ages", year) & one_named
    beside &= entered | ~(apart | guessed)
    # Without roles on a return, a parent and a grown child can look like a couple.
    returns = person.tax_unit.reference_entity.members_entity_id
    for parent in (first, second):
        beside &= ~((parent >= 0) & (returns[parent] == returns) & active_filer[parent])
    # Match the separate-return spouse in section 4.1 (wi_shares_is_outside_group).
    # With just two adults, a parent link between them rules out the couple.
    unit = person.spm_unit
    adult = person("age", year) >= 18
    reports_spouse = (
        adult
        & filer
        & (person.marital_unit.nb_persons() == 1)
        & person.tax_unit("cohabitating_spouses", year)
    )
    linked_parent = np.zeros(person.count, dtype=bool)
    related = np.zeros(person.count, dtype=bool)
    parent_in_marriage = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        local = (index >= 0) & (units[index] == units)
        linked_parent[index[local & ~adult]] = True
        related |= local & adult & adult[index]
        parent_in_marriage |= local & (marriages[index] == marriages)
    working_spouse = reports_spouse & active
    beside |= (
        reports_spouse
        & (unit.sum(adult) == 2)
        & (unit.sum(reports_spouse) == 2)
        & unit.any(linked_parent & reports_spouse)
        & (unit.sum(working_spouse) - working_spouse > 0)
        & ~unit.any(related)
    )
    # An explicit marital pair can identify the spouse across returns even
    # with other adults present. Check both homes and links within that pair.
    couple = person.marital_unit
    beside |= (
        filer
        & (couple.nb_persons() == 2)
        & (couple.sum(units) == 2 * units)
        & (couple.sum(returns) != 2 * returns)
        & ~couple.any(parent_in_marriage)
        & (couple.sum(active_filer) - active_filer > 0)
    )
    for own, other in ((first, second), (second, first)):
        pair = child & (own >= 0) & (other >= 0)
        pair = pair & (units[own] == units) & (units[other] == units)
        pair = pair & active[other]
        beside[own[pair]] = True
    # A dependent with a child in care is that child's parent, not the couple.
    # Without an activity or an active second parent, no care is due for the child.
    in_care = child & (person("pre_subsidy_childcare_expenses", year) > 0)
    parent = is_parent_of_child_in_spm_unit(person, year, in_care)
    idle = parent & ~filer & ~active & ~beside
    return beside & ~person.spm_unit.any(idle)


class wi_shares_parent_in_approved_activity(Variable):
    value_type = bool
    entity = Person
    label = "Wisconsin Shares parent in an approved activity or excused from it"
    definition_period = MONTH
    defined_for = StateCode.WI
    reference = (
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=35",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=44",
        "https://docs.legis.wisconsin.gov/code/admin_code/dcf/201_252/201.pdf#page=5",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/III/155/1m/a",
    )

    def formula(person, period, parameters):
        # Approved activities include employment and self-employment,
        # education, Wisconsin Works (W-2) participation, and Tribal TANF
        # (Sections 4.8 and 5.1; Wis. Stat. § 49.155(1m)(a)1.-6.). There is
        # no minimum-hours requirement. A self-employment loss still
        # evidences active self-employment. Farm profit or loss is entered
        # in farm_operations_income only. weekly_hours_worked_before_lsr is
        # used instead of weekly_hours_worked to avoid a labor-supply
        # response cycle.
        # This proxy is over-inclusive relative to the statute's closed
        # list: the statutory education pathways are limited (high school
        # or its equivalent for minor/young parents, or courses tied to an
        # employability plan), while is_full_time_student counts any
        # full-time student regardless of age or program, so the variable
        # errs toward eligibility.
        is_employed = (
            (person("weekly_hours_worked_before_lsr", period.this_year) > 0)
            | (person("employment_income", period) > 0)
            | (person("self_employment_income", period) != 0)
            | (person("sstb_self_employment_income", period) != 0)
            | (person("farm_operations_income", period) != 0)
        )
        is_student = person("is_full_time_student", period.this_year)
        is_tanf_enrolled = person.spm_unit("is_tanf_enrolled", period)
        active = is_employed | is_student | is_tanf_enrolled
        # Wis. Admin. Code DCF 201.039(4)(a), in these words since August 1, 2019,
        # and Handbook section 5.2: a parent is excused beside a parent in an
        # approved activity if a condition rules out both an activity and the care
        # of the child. An only parent isn't excused.
        p = parameters(period).gov.states.wi.dcf.shares.eligibility
        if not p.medical_exemption_applies:
            return active
        # Only an entry excuses a parent. It stands for a statement from a doctor,
        # physician assistant, nurse practitioner, psychiatrist or psychologist on
        # both limits. No other entry shows both, is_incapable_of_self_care
        # included. An entry counts for the month or the year that it names.
        certification = "wi_shares_certified_exempt_from_activity"
        excused = reported(person, certification, period) & person(
            certification, period
        )
        return active | (excused & _other_parent_active(person, period, active))
