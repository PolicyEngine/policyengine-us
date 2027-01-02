from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_stepparent import (
    paid_premiums,
    spouse_index,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_meets_deprivation_requirement import (
    _is_able,
    entered_left_out_child,
    names_entered_stepparent,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.nd_tanf_work_child_care_expenses import (
    deductible_child_care,
    stepparent_pays_child_care,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def income_left(
    person, period, parameters, stepparent, child_care=0, *, single_stepchild=False
):
    """A stepparent's income after everything that comes off."""
    year = period.this_year
    p = parameters(period).gov.states.nd.dhs.tanf
    # The time-limited share of wages isn't for stepparents (400-19-105-25).
    wages = person("tanf_gross_earned_income", period)
    expense = p.income.deductions.standard_employment_expense
    earned = max_(wages - max_(wages * expense.rate, expense.minimum), 0)

    # None of the stepparent's own dependents is in the TANF household.
    first, second = co_resident_parent_indices(person, year)
    stepchild, shared = names_entered_stepparent(
        person, period, first, second, _is_able(person, period, parameters)
    )
    # A shared child still in the grant cannot raise the allowance as well.
    # The preliminary care comparison uses only homes with one stepchild.
    # Shared children in other homes depend on that same budget decision.
    if not single_stepchild and np.any(shared):
        stepchild |= shared & ~person("nd_tanf_is_left_out_child", period)
    dependents = linked_child_count(
        person, year, person("is_tax_unit_dependent", year) & ~stepchild
    )
    # A stepparent has to support the parent's children too (N.D.C.C. 14-09-09).
    # The needs of one on SSI aren't in the grant.
    names_stepparent = ~stepchild & (
        ((first >= 0) & stepparent[first]) | ((second >= 0) & stepparent[second])
    )
    on_ssi = person("nd_tanf_receives_ssi", period) & person(
        "is_tax_unit_dependent", year
    )
    children_on_ssi = linked_child_count(person, year, on_ssi & ~names_stepparent)
    spouse = spouse_index(person, period)
    parents_children = where(spouse >= 0, children_on_ssi[spouse], 0)
    # A child who is entered as left out is a child of both. A child on SSI without ids
    # is one of the two spouses'. Both count here, also where no id says so.
    qualifies = person("is_person_demographic_tanf_eligible", period)
    both_ids = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    left_out = entered_left_out_child(person, period) & ~both_ids
    by_entry = where(
        on_ssi,
        qualifies & ~has_parent_ids(person, year),
        left_out & ~names_stepparent,
    )
    size = min_(
        dependents + parents_children + person.spm_unit.sum(by_entry),
        p.benefit.max_children,
    ).astype(int)
    own_needs = p.benefit.standard_of_need[np.ones_like(size)][size]

    # Support is the income of the child it is for, and it is entered for that
    # child. What is entered for the stepparent is for a child who lives
    # elsewhere, and then it is the stepparent's income (400-19-55-20-15-02).
    support = person("nd_tanf_child_support_received", period)
    excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
    counted_support = max_(max_(support, 0) - excluded, 0)
    unearned = person("nd_tanf_gross_unearned_income", period) - support

    paid = add(person, period, ["child_support_expense", "alimony_expense"])
    expenses = max_(paid, 0) + paid_premiums(person, period) + child_care
    income = earned + unearned + counted_support - own_needs - expenses
    ssi = person("nd_tanf_receives_ssi", period)
    return where(ssi, 0, max_(income, 0))


class nd_tanf_stepparent_income(Variable):
    value_type = float
    entity = Person
    label = "Stepparent income that counts for North Dakota TANF"
    documentation = (
        "What is left of a stepparent's income after the employment expense, the "
        "standard of need for the stepparent, their own dependents at home and the "
        "parent's children on SSI, the child or spousal support that they pay and "
        "their health insurance premiums (health_insurance_premiums, or else "
        "health_insurance_premiums_without_medicare_part_b or "
        "other_health_insurance_premiums, and pre_tax_health_insurance_premiums). "
        "Child support that is entered for the stepparent is part of it, so enter "
        "support for a child at home for that child. It counts as unearned income of "
        "the parent and children. From April 2026 the cost of child care "
        "(nd_tanf_work_child_care_expenses) comes off too if the stepparent is the "
        "only one with earnings, apart from people outside the household. If somebody "
        "else has earnings too, it comes off the income used for the grant instead "
        "(see nd_tanf_budgets_stepfamily). The state also takes off support for tax "
        "dependents who live elsewhere. The model doesn't: enter what is left. If a "
        "parent marries while the family gets TANF, the "
        "state counts nothing for six months: enter 0, and enter "
        "nd_tanf_is_stepparent, because the model keeps the grant of a family that "
        "already gets TANF as it was. An entry for one person sets everybody without "
        "an entry to 0, so enter it for each stepparent in the run."
    )
    unit = USD
    definition_period = MONTH
    defined_for = "nd_tanf_is_stepparent"
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_20.htm",
        # N.D.A.C. 75-02-01.2-44(5)(a) and -60, PDF pages 33, 41
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=33",
    )

    def formula(person, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            # No stepparent is told apart before then.
            return person.filled_array(0)
        stepparent = person("nd_tanf_is_stepparent", period)
        return income_left(person, period, parameters, stepparent)

    def formula_2026_04_01(person, period, parameters):
        stepparent = person("nd_tanf_is_stepparent", period)
        outside = person("nd_tanf_is_outside_household", period)
        pays = stepparent_pays_child_care(person, period, stepparent, outside)
        child_care = where(pays, deductible_child_care(person.spm_unit, period), 0)
        return income_left(person, period, parameters, stepparent, child_care)
