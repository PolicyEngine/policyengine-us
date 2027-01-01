from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    established_parent_indices,
)


def split_family(person, period):
    """Identify one unmarried couple and the members a split would exclude."""
    year = period.this_year
    rows = np.arange(person.count)
    unit = person.spm_unit.reference_entity.members_entity_id
    child = person("mo_tanf_dependent_child", period)
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    two_ids = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    first, second = established_parent_indices(person, period)
    first_here = (first >= 0) & (unit[first] == unit)
    second_here = (second >= 0) & (unit[second] == unit)
    common = child & first_here & second_here
    # A missing link can be an absent parent or an explicitly ruled-out
    # relationship. A blank ID leaves the relationship unknown.
    from_before = (
        child & two_ids & ((first_here & (second < 0)) | (second_here & (first < 0)))
    )

    def shared_parent(parent, children):
        """Return the same parent for every selected child in the unit, else -1."""
        lowest = person.spm_unit.min(where(children, parent, np.inf))
        highest = person.spm_unit.max(where(children, parent, -np.inf))
        return where(lowest == highest, lowest, -1)

    # Sort the two links so that parent slot order can vary across children.
    one = shared_parent(np.minimum(first, second), common)
    other = shared_parent(np.maximum(first, second), common)
    applicant = shared_parent(np.maximum(first, second), from_before)
    second_parent = where(applicant == one, other, one)
    couple = (rows == one) | (rows == other)
    married = person.marital_unit.nb_persons() > 1
    caretaker = person("mo_tanf_is_non_parent_caretaker", year)
    parent = person("mo_tanf_is_parent_of_dependent_child", year)
    status_eligible = person("mo_tanf_immigration_status_eligible", period)
    splits = (
        (one >= 0)
        & (other >= 0)
        & ((applicant == one) | (applicant == other))
        & person.spm_unit.any(from_before & status_eligible)
        # Under DSS 0210.005.05, the second parent is already outside the
        # unit if no shared child meets the immigration requirements.
        & person.spm_unit.any(common & status_eligible)
        & ~person.spm_unit.any(child & ~common & ~from_before)
        & ~person.spm_unit.any(couple & (married | caretaker | child))
        & ~person.spm_unit.any(parent != couple)
    )
    return couple & splits, splits & (common | (rows == second_parent))


def passes_together(person, period, parameters, family):
    """Apply the three mo_tanf_income_eligible tests before deciding membership."""
    p = parameters(period).gov.states.mo.dss.tanf
    spm_unit = person.spm_unit

    def total(amount):
        # Match the precision of the stored income variables at strict limits.
        return spm_unit.sum(amount).astype(np.float32)

    def table(schedule, size):
        most = schedule.base_table_max_size
        extra = max_(size - most, 0) * schedule.additional_person_increment
        return schedule.amount[clip(size, 1, most)] + extra

    status_eligible = person("mo_tanf_immigration_status_eligible", period)
    child = person("mo_tanf_dependent_child", period)
    member = family & ~person("mo_tanf_receives_excluding_benefit", period)
    size = total(member & status_eligible).astype(int)
    # DSS 0210.005.10 counts the income of a parent left out for immigration
    # status, but excludes the income of a child left out for that reason.
    counted = member & (status_eligible | ~child)
    working = counted & ~person("is_mo_tanf_earned_income_exempt", period)
    earned = person("mo_tanf_gross_earned_income_person", period) * working
    gross = total(earned)
    new_spouse = person("mo_tanf_new_spouse_income_and_assets_disregarded", period)
    sources = p.income.sources.unearned
    unearned = total(add(person, period, sources) * counted * ~new_spouse)
    two_thirds = p.earned_income_disregard.two_thirds_disregard.percentage
    qualifies = person("mo_tanf_qualifies_for_two_thirds_disregard", period)
    disregarded = total(earned * qualifies) * two_thirds
    deductions = total(
        person("mo_tanf_earned_income_deductions_person", period) * working
    ) + spm_unit("mo_tanf_child_care_deduction", period)
    need = table(p.standard_of_need, size)
    return (
        (gross + unearned < need * p.income_limit.rate)
        & (max_(gross - disregarded, 0) + unearned < need)
        & (max_(gross - deductions, 0) + unearned < table(p.maximum_benefit, size))
    )


class mo_tanf_is_left_out_with_common_child(Variable):
    value_type = bool
    entity = Person
    label = "Left out when a Missouri TANF household is split"
    definition_period = MONTH
    documentation = (
        "If the whole family fails an income test, an unmarried parent can "
        "apply for children from a previous relationship. The other parent "
        "and their children in common are left out. Enter both parent IDs "
        "for every dependent child. An ID that matches nobody in the home "
        "means that parent lives elsewhere."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/"
    )
    defined_for = StateCode.MO

    def formula_2011_12_01(person, period, parameters):
        couple, left_out = split_family(person, period)
        left_out = left_out & (person.household("state_code_str", period) == "MO")
        if not left_out.any():
            return left_out
        # DSS 0210.005.05 requires the whole family to apply first.
        family = couple | person("mo_tanf_dependent_child", period)
        return left_out & ~passes_together(person, period, parameters, family)
