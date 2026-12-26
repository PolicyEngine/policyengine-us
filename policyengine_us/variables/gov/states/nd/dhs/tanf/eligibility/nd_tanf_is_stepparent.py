from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_meets_deprivation_requirement import (
    _is_able,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def spouse_index(person, period):
    """Row of each caretaker's spouse in the same SPM unit, or -1.

    Spouses share a return or a marital unit. Without roles, the model can take a
    parent and a grown child for a couple. An id that names one of the two as the
    other's parent rules that out.
    """
    year = period.this_year
    rows = np.arange(person.count)
    unit = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    is_caretaker = person("nd_tanf_is_caretaker", period)
    filer = is_caretaker & person("is_tax_unit_head_or_spouse", year)
    spouse = np.full(person.count, -1)
    for group, members in (
        (person.marital_unit, is_caretaker),
        (person.tax_unit, filer),
    ):
        pair = members & (group.sum(members) == 2)
        other = where(pair, group.sum(where(members, rows, 0)) - rows, -1).astype(int)
        related = (
            (first == other)
            | (second == other)
            | (first[other] == rows)
            | (second[other] == rows)
        )
        found = pair & (unit[other] == unit) & ~related
        spouse = where(found, other, spouse)
    return spouse


def paid_premiums(person, period):
    """Health insurance premiums that each person pays."""
    # The direct input replaces the one without Medicare Part B, and that one includes
    # the other premiums. None of them holds pre-tax premiums.
    direct = person("health_insurance_premiums", period)
    without_part_b = person("health_insurance_premiums_without_medicare_part_b", period)
    other = person("other_health_insurance_premiums", period)
    pre_tax = person("pre_tax_health_insurance_premiums", period)
    reported = where(direct > 0, direct, max_(without_part_b, other))
    return max_(reported, 0) + max_(pre_tax, 0)


def is_stepparent_by_ids(person, period, parameters):
    """The stepparents, before nd_tanf_budgets_stepfamily looks at the whole unit."""
    year = period.this_year
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    parent = person("nd_tanf_is_known_parent", period)
    ssi = person("nd_tanf_receives_ssi", period)
    spouse = spouse_index(person, period)
    married_to_parent = (spouse >= 0) & parent[spouse]
    is_child = qualifies & ~is_caretaker
    without_ids = is_child & ~has_parent_ids(person, year)

    # A single id can leave out a second parent at home. That matters if one of the
    # two is incapacitated, because the parent is an eligible caretaker then, or if
    # this person earns and pays support or premiums. So the ids then have to show that
    # this person isn't the parent: every child has two ids, or a child names this
    # person. Somebody on SSI stays out either way.
    incapacitated = is_caretaker & ~_is_able(person, period, parameters)
    either_incapacitated = incapacitated | incapacitated[spouse]
    earns = person("tanf_gross_earned_income", period) > 0
    support_paid = add(person, period, ["child_support_expense", "alimony_expense"])
    pays = (support_paid > 0) | (paid_premiums(person, period) > 0)
    both_ids = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    ids_are_complete = ~person.spm_unit.any(is_child & ~both_ids) | (
        linked_child_count(person, year) > 0
    )
    known = ids_are_complete | ssi | ~(either_incapacitated | (earns & pays))

    # The grant stays as it was where no entry settles the rule for stepparents:
    # the parent gets SSI (the manual and the code differ), the family already got
    # aid (a stepparent's income doesn't count for six months after a marriage), or
    # support is entered for the parent and every eligible child gets SSI.
    enrolled = person.spm_unit("is_tanf_enrolled", period)
    support = max_(person("nd_tanf_child_support_received", period), 0) - max_(
        person("nd_tanf_excluded_child_support", period), 0
    )
    eligible_child = is_child & person("nd_tanf_meets_deprivation_requirement", period)
    all_on_ssi = ~person.spm_unit.any(eligible_child & ~ssi)
    unsettled = enrolled | ssi[spouse] | (all_on_ssi & (support[spouse] > 0))
    return (
        is_caretaker
        & ~parent
        & married_to_parent
        & ~person.spm_unit.any(without_ids)
        & known
        & ~unsettled
    )


class nd_tanf_is_stepparent(Variable):
    value_type = bool
    entity = Person
    label = "Stepparent whom North Dakota TANF doesn't pay for"
    documentation = (
        "The spouse of a parent, without an eligible child of their own at home. "
        "Only parent ids show this. If a child has none, or the ids name both "
        "spouses, nobody counts as a stepparent. If a child's ids name only one of "
        "two parents at home, the other one counts as a stepparent, so enter both. "
        "If one of the two is incapacitated, disabled, on SSI or 65 or older, or the "
        "other one earns wages and pays support or health insurance premiums, a "
        "child with only one id doesn't make the other one a stepparent. Then enter "
        "the second id too: an id that names nobody at home shows a parent who lives "
        "elsewhere. "
        "Nobody counts as a stepparent either if the parent gets SSI, if the family "
        "already gets TANF (is_tanf_enrolled), or if every eligible child gets SSI "
        "and support is entered for the parent. To apply the rule for stepparents to "
        "such a family, enter this variable, and nd_tanf_is_left_out_child for a "
        "child of both spouses. See nd_tanf_budgets_stepfamily for the whole home. "
        "The grant leaves out a stepparent's needs and counts part of their income "
        "(nd_tanf_stepparent_income). An entry for one person sets everybody without "
        "an entry to false, so enter it for each person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        # "No stepparent may be included as a second eligible caretaker"
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        # N.D.A.C. 75-02-01.2-01(12), PDF pages 4-5
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=4",
    )

    def formula(person, period, parameters):
        return is_stepparent_by_ids(person, period, parameters) & person.spm_unit(
            "nd_tanf_budgets_stepfamily", period
        )
