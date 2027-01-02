import numpy as np

from policyengine_us.model_api import (
    MONTH,
    MONTHS_IN_YEAR,
    WEEKS_IN_YEAR,
    add,
    has_input_for_period,
    max_,
    min_,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    unlinked_parent,
)

# Somebody at least this much younger could be a person's child.
# Not parameterized because this is an imputation rather than a policy rule.
MIN_YEARS_OLDER = 12


def entered_for(person, name, year, *, require_rows=False):
    """Who has an entry of their own for a yearly variable.

    An entry for one person fills in the rows of everybody else. The situation still
    shows who has one. Data without such rows doesn't, so there an entry counts for
    everybody unless the caller requires individual rows.
    """
    sim = person.simulation
    if not has_input_for_period(sim, name, year):
        return person.filled_array(False)
    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people", {})
    if not people:
        return person.filled_array(not require_rows)
    entered = []
    for row in people.values():
        value = row.get(name)
        if isinstance(value, dict):
            value = value.get(str(year), value.get(year.start.year))
        entered.append(value is not None)
    return np.resize(entered, person.count)


def yearly(amount, parts_of_a_cent=1):
    """Monthly amounts as 64-bit yearly amounts, rounded to the nearest cent.

    Yearly entries have whole cents, so this takes out what storing a twelfth in
    32 bits added. A sum of several amounts, or one from $65,536 a year, can still
    be a cent off. ``whole_cents`` isn't. Earnings after a 75% disregard have
    quarters of a cent: pass 4 for those.
    """
    parts = 100 * parts_of_a_cent
    return np.round(amount.astype(np.float64) * MONTHS_IN_YEAR * parts) / parts


def entered_by_month(person, period, total, amount):
    """Yearly amounts of a total that is entered for the month.

    A stored amount that stands for a whole cent counts as twelve times that cent.
    From $8,192 a month, twelve times the stored amount can be a cent off. Others
    are twelfths of an amount entered for the year. Twelve identical entries
    can be the stored twelfths of a single yearly input.
    """
    uniform = np.ones(person.count, dtype=bool)
    for month in period.this_year.get_subperiods(MONTH):
        if not has_input_for_period(person.simulation, total, month):
            uniform[:] = False
            break
        uniform &= person(total, month) == amount
    stored = amount.astype(np.float32)
    exact = stored.astype(np.float64)
    cent = np.round(exact, 2)
    is_whole_cent = np.abs(exact - cent) <= np.spacing(np.abs(stored)) / 2
    return np.where(
        is_whole_cent & ~uniform, np.round(cent * MONTHS_IN_YEAR, 2), yearly(amount)
    )


def whole_cents(person, period, total, sources):
    """The yearly amount of a monthly ``total``, to the cent.

    An amount entered for the month itself counts twelve times, however close it
    is to a twelfth of the year's. Without one, this adds up the yearly amounts of
    the ``sources``, each rounded to the cent. From $131,072 a year, 32 bits can't
    tell every cent apart.
    """
    monthly = person(total, period)
    if has_input_for_period(person.simulation, total, period):
        return entered_by_month(person, period, total, monthly)
    by_month = yearly(monthly)
    by_year = np.zeros(person.count)
    for source in sources:
        amount = add(person, period.this_year, [source])
        by_year = by_year + np.round(amount.astype(np.float64), 2)
    return by_entries(by_year, by_month)


def by_entries(from_entries, by_month):
    """What the entries add up to, unless the model works out another amount."""
    cent_a_month = 0.01 * MONTHS_IN_YEAR
    same = np.isclose(from_entries, by_month, rtol=1e-6, atol=cent_a_month)
    return np.where(same, from_entries, by_month)


def gross_earned(person, period, parameters):
    """Yearly earnings, in whole cents."""
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    return whole_cents(person, period, "tanf_gross_earned_income", sources)


def gross_unearned(person, period, parameters):
    """Yearly unearned income without child support, in whole cents.

    The total can be entered for the month, and so can each of its two parts.
    """
    total = "nj_wfnj_unearned_income"
    monthly = person(total, period)
    if has_input_for_period(person.simulation, total, period):
        return entered_by_month(person, period, total, monthly)
    by_month = yearly(monthly)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
    federal = whole_cents(person, period, "tanf_gross_unearned_income", sources)
    compensation = whole_cents(
        person,
        period,
        "nj_wfnj_monthly_workers_compensation",
        ["workers_compensation"],
    )
    # The federal list has child support too.
    support = whole_cents(
        person, period, "child_support_received", ["child_support_received"]
    )
    return by_entries(federal + compensation - support, by_month)


def known_couple(person, year):
    """Whether the two people in a marital unit can't be a parent and a child.

    Without entered marital units, the model pairs the two oldest adults of a tax
    unit, who can be a grandparent and a parent. So the two are less than 12 years
    apart in age, or a child's ids name both.
    """
    age = person("age", year)
    marital = person.marital_unit
    close = marital.max(age) - marital.min(age) < MIN_YEARS_OLDER
    couple = marital.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    both = (first >= 0) & (second >= 0) & (couple[first] == couple[second])
    rows = np.arange(person.count)
    return close | np.isin(rows, first[both]) | np.isin(rows, second[both])


def presumed_parents(person, year):
    """Adults who count as the parents of the children without ids in their unit.

    Those are the unlinked parents. If there are none, known parents in the unit
    stand in for them, or else its adults who are nobody's tax dependents.
    """
    is_parent = person("is_parent", year)
    unlinked = unlinked_parent(person, year)
    stand_in = (
        (person("age", year) >= 18)
        & ~person("is_tax_unit_dependent", year)
        & ~person.spm_unit.any(unlinked)
        & (is_parent | ~person.spm_unit.any(is_parent))
    )
    return unlinked | stand_in


def parents_by_count(person, period):
    """Adults whose own_children_in_household shows whose parents they are.

    The count has to cover everybody in the home without parent ids who is young
    enough to be this person's child, apart from their spouse, and the children
    whose ids name them. A smaller count doesn't say which of these people it
    means. It can be a grandmother's count of her grown daughter.
    """
    year = period.this_year
    age = person("age", year)
    without_ids = ~has_parent_ids(person, year)
    child = person("nj_wfnj_dependent_child", period)
    couple = person.marital_unit.reference_entity.members_entity_id
    spouses = known_couple(person, year)
    could_be_theirs = linked_child_count(person, year)
    for other in household_member_indices(person):
        could_be_theirs = could_be_theirs + (
            (other >= 0)
            & without_ids[other]
            & (age - age[other] >= MIN_YEARS_OLDER)
            & ~(spouses & (couple == couple[other]))
        )
    oldest_child = person.spm_unit.max(np.where(child & without_ids, age, 0))
    own_children = person("own_children_in_household", year)
    return (
        ~child
        & (own_children > 0)
        & (own_children >= could_be_theirs)
        & (age - oldest_child >= MIN_YEARS_OLDER)
        & ~person("is_grandparent_raising_grandchild", year)
    )


def may_be_parent(person, period):
    """People who are parents, or who can be by the entries.

    A child without parent ids can be the child of anybody in the unit who is at
    least 12 years older. It isn't if an adult's own_children_in_household covers
    both of them.
    """
    year = period.this_year
    age = person("age", year)
    unit = person.spm_unit
    open_child = person("nj_wfnj_dependent_child", period) & ~has_parent_ids(
        person, year
    )
    youngest = unit.min(np.where(open_child, age, np.inf))
    counted = unit.max(np.where(parents_by_count(person, period), age, 0))
    covered = counted - age >= MIN_YEARS_OLDER
    can_be = (age - youngest >= MIN_YEARS_OLDER) & ~covered
    return person("is_parent", year) | can_be


def deeming_pairs(person, period):
    """Rows of (assistance unit, parent or spouse left out of it), each once.

    A parent whom a child's ids name counts in that child's unit, and a spouse in
    the unit of the member they are married to, even from another SPM unit of
    the household. For immigration-ineligible people, a child without ids gets
    the presumed parents in their own unit.

    Parents and spouses are left out for their immigration status or because
    they receive SSI. By 10:90-3.12(a), a parent's income counts for children
    under 18, and a spouse's for the other spouse whatever their child's age.

    Many SSI recipients live with children who aren't theirs. So their income
    counts only where ``nj_wfnj_family_settled`` is true. An exception is the
    spouse of a pregnant woman without a child at home, less than 12 years apart
    in age: she isn't eligible for TANF by the state plan.
    """
    year = period.this_year
    unit = person.spm_unit.reference_entity.members_entity_id
    rows = np.arange(person.count)
    settled = person.spm_unit("nj_wfnj_family_settled", period)
    # A relative or partner outside the family is neither a deeming spouse
    # nor a parent. Nonmembership alone would misclassify them as on SSI.
    out = person("nj_wfnj_other_adult", period) & settled
    ineligible = ~person("nj_wfnj_immigration_status_eligible", period) & ~out
    in_unit = person("nj_wfnj_unit_member", period)
    on_ssi = ~ineligible & ~in_unit & ~out
    age = person("age", year)
    child = in_unit & (
        (age < 18) | ((age < 19) & person("is_in_secondary_school", year))
    )
    dependent = person("nj_wfnj_dependent_child", period)
    minor = settled & in_unit & dependent & (person("age_in_month", period) < 18)
    parent_on_ssi = settled & on_ssi & ~dependent
    without_ids = ~has_parent_ids(person, year)

    pairs = []
    for parent in co_resident_parent_indices(person, year):
        linked = (parent >= 0) & (
            (child & ineligible[parent]) | (minor & parent_on_ssi[parent])
        )
        pairs.append(np.column_stack((unit[linked], parent[linked])))

    marital = person.marital_unit
    home = person.household.reference_entity.members_entity_id
    lives_with_partner = marital.min(home) == marital.max(home)
    partner_unit = marital.max(np.where(in_unit, unit, -1))
    childless_pregnancy = (
        marital.any(person("is_pregnant", period))
        & ~marital.any(person.spm_unit.any(dependent))
        & known_couple(person, year)
    )
    spouse = (
        (ineligible | parent_on_ssi | (on_ssi & childless_pregnancy))
        & lives_with_partner
        & (partner_unit >= 0)
    )
    pairs.append(np.column_stack((partner_unit[spouse], rows[spouse])))

    own = (
        ineligible
        & presumed_parents(person, year)
        & person.spm_unit.any(child & without_ids)
    ) | (
        parent_on_ssi
        & parents_by_count(person, period)
        & person.spm_unit.any(minor & without_ids)
    )
    pairs.append(np.column_stack((unit[own], rows[own])))
    return np.unique(np.concatenate(pairs), axis=0).astype(int)


def yearly_profit(person, year):
    """Profit from self-employment in whole cents."""
    business = person("self_employment_income_before_lsr", year)
    sstb = person("sstb_self_employment_income_before_lsr", year)
    return np.round(business.astype(np.float64), 2) + np.round(
        sstb.astype(np.float64), 2
    )


def hours_from_profit(profit, period, parameters):
    """Weekly hours: the profit divided by the federal minimum wage.

    Six decimals of an hour tell yearly profits a cent apart.
    """
    minimum_wage = parameters(period).gov.dol.minimum_wage
    return np.round(max_(profit, 0) / (WEEKS_IN_YEAR * minimum_wage), 6)


def support_paid(person, period):
    """Child and spousal support that each person pays, as a yearly amount."""
    return sum(
        whole_cents(person, period, expense, [expense])
        for expense in ("child_support_expense", "alimony_expense")
    )


def after_support_paid(spm_unit, period, income):
    """Yearly income less the support that unit members pay, down to zero.

    Only where the entries settle who the family is and what its income counts.
    """
    person = spm_unit.members
    in_unit = person("nj_wfnj_unit_member", period)
    paid = spm_unit.sum(support_paid(person, period) * in_unit)
    settled = spm_unit("nj_wfnj_family_settled", period)
    return income - min_(paid * settled, max_(income, 0))


def deemed_income(spm_unit, period, parameters, earned):
    """Yearly income of parents and spouses left out, by assistance unit.

    ``earned`` holds each person's yearly earnings as the test counts them. Their
    unearned income is added and the support they pay is taken off.
    """
    person = spm_unit.members
    unearned = gross_unearned(person, period, parameters)
    net = earned + unearned - support_paid(person, period)
    return max_(sum_by_unit(spm_unit, deeming_pairs(person, period), net), 0)


def sum_by_unit(spm_unit, pairs, amount):
    return np.bincount(
        pairs[:, 0], weights=amount[pairs[:, 1]], minlength=spm_unit.count
    )
