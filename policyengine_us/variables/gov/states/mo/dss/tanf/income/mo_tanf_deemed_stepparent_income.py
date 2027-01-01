from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    established_parent_indices,
    parents_of,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    household_member_indices,
)


class mo_tanf_deemed_stepparent_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri TANF deemed stepparent income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Income of a parent's spouse who is not a parent of the unit's children. "
        "Needs a known parent ID for every dependent child in the unit, because "
        "without one the model cannot tell a stepparent from a parent."
    )
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-45/",
        "https://dssmanuals.mo.gov/wp-content/uploads/2019/04/TA-AppendixB.pdf#page=1",
    )
    defined_for = StateCode.MO

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(deemed_by_recipient(spm_unit, period, parameters))


def deemed_by_recipient(spm_unit, period, parameters):
    """Assign deemed income to the parent whose case receives it."""
    person = spm_unit.members
    year = period.this_year
    p = parameters(period).gov.states.mo.dss.tanf
    rows = np.arange(person.count)
    # For double stepparents the spouse's case excludes the earner
    # and the earner's own children even on a joint return.
    case = person("mo_tanf_double_stepparent_case", period)
    spm_id = spm_unit.members_entity_id + (case == 2) * spm_unit.count
    tax_unit_id = person.tax_unit.reference_entity.members_entity_id
    household_id = person.household.reference_entity.members_entity_id
    status_eligible = person("mo_tanf_immigration_status_eligible", period)
    child = person("mo_tanf_dependent_child", period) & status_eligible
    member = person("mo_tanf_is_assistance_unit_member", period)
    excluding_benefit = person("mo_tanf_receives_excluding_benefit", period)
    parent = person("mo_tanf_is_parent_of_dependent_child", year)

    # The income counts in the spouse's unit. That can be a different
    # SPM unit when each spouse has children of their own.
    first = person.marital_unit.value_nth_person(0, rows, default=-1)
    second = person.marital_unit.value_nth_person(1, rows, default=-1)
    spouse = where(first == rows, second, first)
    married = (spouse >= 0) & (household_id[spouse] == household_id)
    spouse_unit = spm_id[spouse]

    # The spouse must be a parent with a child in that unit. A parent on
    # SSI or a state supplement is payee-only but still has a case.
    own_unit_parent = parent & parents_of(person, period, child, spm_id)
    unit_parent = own_unit_parent & (member | excluding_benefit)
    unknown_child = child & ~has_parent_ids(person, year)
    unit_links_known = ~person.spm_unit.any(unknown_child)
    parent_in_spouse_unit = np.zeros(person.count, dtype=bool)
    for index in established_parent_indices(person, period):
        relevant = child & (index >= 0) & (spouse_unit[index] == spm_id)
        parent_in_spouse_unit[index[relevant]] = True
    stepparent = (
        married
        & unit_parent[spouse]
        & unit_links_known[spouse]
        & ~(parent & parent_in_spouse_unit)
        & ~(member & (spm_id == spouse_unit))
        & ~excluding_benefit
        & ~person("mo_tanf_new_spouse_income_and_assets_disregarded", period)
    )

    # Step 3 allows the full need standard for the stepparent and the
    # people in the home whom they claim or could claim as dependents,
    # if those people's needs are outside the unit. The model counts tax
    # dependents on the stepparent's own return, those who name the
    # stepparent as a parent, and a child of the stepparent whom nobody
    # claims and who meets the age test of 26 U.S.C. 152(c)(3). A
    # child who files jointly with a spouse can't be claimed (152(b)(2)).
    tax_dependent = person("is_tax_unit_dependent", year)
    age_limit = parameters(year).gov.irs.dependent.ineligible_age
    meets_age_test = (
        person("age", year)
        < where(
            person("is_full_time_student", year),
            age_limit.student,
            age_limit.non_student,
        )
    ) | person("is_permanently_and_totally_disabled", year)
    files_jointly = person("is_tax_unit_head_or_spouse", year) & person.tax_unit(
        "tax_unit_is_joint", year
    )
    could_be_claimed = meets_age_test & ~files_jointly
    files_return = person("is_tax_unit_head_or_spouse", year) & ~tax_dependent
    payable = member & status_eligible
    dependents = np.zeros(person.count, dtype=int)
    named = [person(f"co_resident_parent_{n}_index", year) for n in (1, 2)]
    for other in household_member_indices(person):
        own_child = (named[0][other] == rows) | (named[1][other] == rows)
        on_return = files_return & (tax_unit_id[other] == tax_unit_id)
        claimable = (tax_dependent[other] & (on_return | own_child)) | (
            own_child & could_be_claimed[other]
        )
        in_unit = payable[other] & (spm_id[other] == spouse_unit)
        dependents += (other >= 0) & (other != rows) & claimable & ~in_unit
    # A reported total also covers claimable relatives the links miss.
    reported = person("mo_tanf_stepparent_dependent_count", period)
    size = 1 + where(reported >= 0, reported, dependents)
    need = p.standard_of_need
    allowance = need.amount[min_(size, need.base_table_max_size)] + (
        max_(size - need.base_table_max_size, 0) * need.additional_person_increment
    )

    # Steps 1, 2 and 4. The $90 comes off earnings only, and earnings
    # that would be excluded for a claimant are excluded here too.
    exempt = person("is_mo_tanf_earned_income_exempt", period)
    earned = person("mo_tanf_gross_earned_income_person", period) * ~exempt
    net_earned = max_(earned - p.earned_income_disregard.amount, 0)
    unearned = add(person, period, p.income.sources.unearned)
    support = max_(person("mo_tanf_stepparent_support_paid_outside_home", period), 0)
    deemed = max_(net_earned + unearned - allowance - support, 0)
    return np.bincount(
        spouse[stepparent],
        weights=deemed[stepparent],
        minlength=person.count,
    )
