"""Split Iowa child care between a minor parent's application and the adults'.

IAC 441-170.1 defines "parent" as the parent of the child receiving child care
assistance. So a minor is the parent on the application only for care of the
minor's own child, not for a younger sibling's care. Parent ids show whose
child is in paid care. The functions for families, income and limits serve only
SPM units where they do (ia_cca_minor_parent_is_known).
"""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ia.hhs.cca.ia_cca_provider_type import (
    IACCAProviderType,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def parent_rows(person, period):
    """Return the rows of each person's parents in the household, or -1.

    Parent ids name them. If the ids name only one parent in the household,
    that parent's spouse is the other: someone who shares a marital unit with
    the parent. A person who only reports a child isn't named.
    """
    rows = co_resident_parent_indices(person, period)
    named, second = np.maximum(*rows), np.minimum(*rows)
    spouse = np.where(named >= 0, _ssi_spouse_index(person, period)[named], -1)
    return named, np.where(second >= 0, second, spouse)


def is_child_of(person, period, parents):
    """Whether a boolean selection of people includes a co-resident parent."""
    first, second = parent_rows(person, period)
    return ((first >= 0) & parents[first]) | ((second >= 0) & parents[second])


def child_count(person, period, children=None):
    """Count each person's children, or those in a boolean selection of people."""
    rows = np.concatenate(
        [
            row if children is None else row[children]
            for row in parent_rows(person, period)
        ]
    )
    return np.bincount(rows[rows >= 0], minlength=person.count)


def is_young(person, period, parameters):
    """Whether each person is within the ages of a child whose earnings don't count.

    Through 2026, the age is higher for a full-time student (IAC 441-170.2(1)"d").
    """
    year = period.this_year
    p = parameters(period).gov.states.ia.hhs.cca.income
    age = np.floor(person("age", year))
    is_student = person("is_full_time_student", year)
    return (age <= p.minor_earnings_age) | (is_student & (age <= p.minor_student_age))


def is_minor(person, period, parameters):
    """Identify dependent minors by age (Iowa Code 599.1), independently of wages."""
    year = period.this_year
    if period.start.year < 2023:
        return is_young(person, period, parameters) & ~person(
            "is_tax_unit_head_or_spouse", year
        )
    return ~person("is_adult", year) & ~person("is_tax_unit_head_or_spouse", year)


def is_of_age(person, period, parameters):
    """Whether each person is of full age. Marriage ends minority (Iowa Code 599.1)."""
    is_married = _ssi_spouse_index(person, period.this_year) >= 0
    return is_married | ~is_minor(person, period, parameters)


def is_in_care(person, period):
    """Whether each person is an eligible child with hours in care."""
    return person("ia_cca_eligible_child", period) & (
        person("childcare_hours_per_week", period.this_year) > 0
    )


def is_in_paid_care(person, period):
    """Whether each person is an eligible child in care that costs something."""
    expenses = person("pre_subsidy_childcare_expenses", period.this_year)
    return is_in_care(person, period) & (expenses > 0)


def has_in_home_provider(person, period):
    """Whether each person's provider comes to the home."""
    provider_type = person("ia_cca_provider_type", period)
    return provider_type == IACCAProviderType.IN_HOME


def needs_aid(person, period):
    """Whether each person is a child in care who counts for the family fee.

    A child in free care doesn't count. If a provider comes to the home, all of
    the family's children in care are with that provider (Employees' Manual
    13-G, page 95). One bill may cover them all, so each of them counts.
    """
    in_care = is_in_care(person, period)
    in_home = in_care & has_in_home_provider(person, period)
    on_minors = is_child_on_minors_application(person, period)
    family_has_in_home = where(
        on_minors,
        person.spm_unit.any(in_home & on_minors),
        person.spm_unit.any(in_home & ~on_minors),
    )
    return is_in_paid_care(person, period) | (in_care & family_has_in_home)


def is_child_on_minors_application(person, period):
    """Whether each person is a child in the family of a minor who applies.

    The parents in that family apply. If one of them needs care too, that care
    isn't on their own application.
    """
    in_family = person("ia_cca_in_minor_parent_family", period)
    is_parent = child_count(person, period.this_year, in_family) > 0
    return in_family & ~is_parent


def is_in_adults_care(person, period):
    """Whether each person is a child in care on the adults' application.

    A minor parent's own application takes that parent's children. Where the
    entries don't show whose child is in care, every eligible child in care is on
    one application.
    """
    on_adults_application = (
        needs_aid(person, period)
        & ~is_child_on_minors_application(person, period)
        & ~person("ia_cca_outside_family", period)
    )
    follows_family = person.spm_unit("ia_cca_uses_family_rules", period)
    return is_in_care(person, period) & (on_adults_application | ~follows_family)


def is_covered(person, period):
    """Whether each person is a child in care whom the adults' application covers."""
    return is_in_adults_care(person, period) & (
        person("is_disabled", period.this_year)
        | person.spm_unit("ia_cca_covers_basic_care", period)
    )


def payable_charges(spm_unit, period, is_paid_for):
    """Return what Iowa pays for some of a family's children, before the fee.

    Iowa pays the charge for each child up to that child's own ceiling: the rate
    times the units of care. The in-home rate "is not a per-child amount. It is
    the maximum amount paid for all the children in a family receiving in-home
    care" (Employees' Manual 13-G, page 106). So all of them together also get no
    more than the rate times the family's half days. Unless entered, assume
    the children attend together.
    """
    person = spm_unit.members
    rate = person("ia_cca_max_rate", period)
    units = person("ia_cca_monthly_units", period)
    capped = min_(person("pre_subsidy_childcare_expenses", period), rate * units)
    provider = has_in_home_provider(person, period)
    in_home = is_paid_for & provider
    # The one SPM unit entry cannot be allocated across two applications.
    attending = provider & is_in_care(person, period)
    on_minor = is_child_on_minors_application(person, period)
    split = spm_unit.any(attending & on_minor) & spm_unit.any(attending & ~on_minor)
    weekly = spm_unit("ia_cca_in_home_half_days_per_week", period.this_year)
    monthly = where(split, 0, weekly) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    family_units = clip(
        monthly, spm_unit.max(units * in_home), spm_unit.sum(units * in_home)
    )
    family_cap = family_units * spm_unit.max(rate * in_home)
    return spm_unit.sum(capped * (is_paid_for & ~in_home)) + min_(
        spm_unit.sum(capped * in_home), family_cap
    )


def children_in_care_on_same_application(person, period):
    """Count the children in care on each person's own application."""
    in_care = is_in_care(person, period)
    on_minors = is_child_on_minors_application(person, period)
    return where(
        on_minors,
        person.spm_unit.sum(in_care & on_minors),
        person.spm_unit.sum(in_care & ~on_minors),
    )


def has_unlinked_child(person, period):
    """Whether each person reports a child whom no id or marriage links to them."""
    year = period.this_year
    linked = child_count(person, year)
    return (person("is_parent", year) & (linked == 0)) | (
        person("own_children_in_household", year) > linked
    )


def may_have_unnamed_parent(person, period, reporters):
    """Whether one of a selection of people may be a person's other parent.

    The entries leave this open if the person's ids have room for another
    parent and no marriage names one. A child of the parent whom the ids name is
    the person's sibling.
    """
    year = period.this_year
    first, second = parent_rows(person, year)
    has_open_id = (person("parent_1_id", year) == 0) | (
        person("parent_2_id", year) == 0
    )
    siblings = np.where(first >= 0, child_count(person, year, reporters)[first], 0)
    return has_open_id & (second < 0) & (person.household.sum(reporters) > siblings)


def parents_meet_need(spm_unit, period, is_parent, min_hours):
    """Whether each parent studies full time or works a number of hours.

    ``min_hours`` is one number, or one for each person.
    """
    year = period.this_year
    person = spm_unit.members
    meets_need = person("is_full_time_student", year) | (
        person("weekly_hours_worked_before_lsr", year) >= min_hours
    )
    return ~spm_unit.any(is_parent & ~meets_need) | spm_unit(
        "meets_ccdf_activity_test", year
    )


def hours_are_open(spm_unit, period, parameters, children):
    """Whether the sources disagree on the hours of work for a minor's children.

    A parent works 32 hours a week. The regulation asks for 28 "if the family
    includes a special needs child" (IAC 441-170.2(2)"d"(2)). Iowa Code
    237A.13(1)"c" asks for 28 only "if the child is a special needs child". This
    is true if a child in basic care would get aid under the regulation only.
    """
    year = period.this_year
    p = parameters(period).gov.states.ia.hhs.cca.activity_requirements
    person = spm_unit.members
    is_disabled = person("is_disabled", year)
    is_parent = child_count(person, year, children) > 0
    in_family = is_parent | is_child_of(person, year, is_parent)
    has_special_needs = spm_unit.any(
        in_family & person("ia_cca_eligible_child", period) & is_disabled
    )
    in_basic_care = children & ~is_parent & ~is_disabled
    return (
        has_special_needs
        & spm_unit.any(in_basic_care)
        & parents_meet_need(spm_unit, period, is_parent, p.weekly_hours_special_needs)
        & ~parents_meet_need(spm_unit, period, is_parent, p.weekly_hours)
        & ~spm_unit("ia_cca_income_exception", period)
    )


def minor_parent_family(person, period, parameters):
    """Return the parents and all members of a minor parent's own family.

    The family is the parents of the minor's child in care and those parents'
    children. The minor's own children count even in free care. A partner's
    other child living with both parents belongs with those parents instead
    (Employees' Manual 13-G, pages 55 and 56).
    """
    year = period.this_year
    minors_child_in_care = (
        person.spm_unit("ia_cca_minor_parent_is_known", period)
        & is_in_paid_care(person, period)
        & is_child_of(person, year, is_minor(person, period, parameters))
    )
    is_parent = child_count(person, year, minors_child_in_care) > 0
    child = is_child_of(person, year, is_parent) & ~is_child_of(
        person, year, ~is_parent
    )
    applying_minor = is_parent & is_minor(person, period, parameters)
    return is_parent, is_parent | child | is_child_of(person, year, applying_minor)


def is_in_adults_family(person, period, parameters):
    """Whether each person is in the family on the adults' application.

    A child whose care is on a minor parent's application isn't (Employees'
    Manual 13-G, pages 55 and 56). Neither is a minor parent's partner of full age
    who isn't the child, the spouse or the co-parent of one of the other adults,
    nor someone whom the entries show to be outside the family. Everyone else is.
    """
    year = period.this_year
    on_minors_application = needs_aid(person, period) & is_child_on_minors_application(
        person, period
    )
    of_age = is_of_age(person, period, parameters)
    minors_child = is_child_of(person, year, is_minor(person, period, parameters))
    has_minors_child = of_age & (child_count(person, year, minors_child) > 0)
    adult = of_age & ~has_minors_child
    adults_child = is_child_of(person, year, adult)
    spouse = _ssi_spouse_index(person, year)
    belongs = (
        ~has_minors_child
        | adults_child
        | (child_count(person, year, adults_child) > 0)
        | ((spouse >= 0) & adult[spouse])
    )
    # A partner is someone whose child's other parent belongs to the family.
    is_partner = child_count(person, year, is_child_of(person, year, belongs)) > 0
    in_split_family = ~on_minors_application & (belongs | ~is_partner)
    is_split = person.spm_unit("ia_cca_minor_parent_is_known", period)
    # A common baby links the teen to the partner, but not to the
    # partner's other application when the teen's own family is outside.
    outside = person("ia_cca_outside_family", period)
    separate_teen = (
        is_minor(person, period, parameters)
        & is_child_of(person, year, outside)
        & (child_count(person, year, on_minors_application) > 0)
    )
    return ~outside & ((in_split_family & ~separate_teen) | ~is_split)


def yearly_income(person, period, parameters, counts_earnings):
    """Return each person's countable income for the year, to the cent."""
    sources = parameters(period).gov.states.ia.hhs.cca.income.countable_income

    def total(variables):
        amounts = 0
        for name in variables:
            # SSI is monthly. All other listed sources are annual.
            monthly = name == "ssi"
            amount = person(name, period if monthly else period.this_year)
            cents = np.rint(amount.astype(np.float64) * 100)
            amounts = amounts + cents * (MONTHS_IN_YEAR if monthly else 1)
        return amounts / 100

    # A net loss from self-employment doesn't offset other income.
    earnings = total(sources.earned_sources) + max_(
        total(sources.self_employment_sources), 0
    )
    return earnings * counts_earnings + total(sources.unearned_sources)


def adults_yearly_income(spm_unit, period, parameters):
    """Return the yearly income that counts on the adults' application.

    A child of the family with a tax return of their own is still a child here. So
    an unmarried child's earnings don't count within the ages of the rule (IAC
    441-170.2(1)"d"), even if that child heads a tax unit.
    """
    year = period.this_year
    person = spm_unit.members
    in_family = is_in_adults_family(person, period, parameters)
    single = _ssi_spouse_index(person, year) < 0
    dependent = ~person("is_tax_unit_head_or_spouse", year)
    child = is_child_of(person, year, in_family)
    counts_earnings = ~(
        single & (dependent | child) & is_young(person, period, parameters)
    )
    return spm_unit.sum(
        yearly_income(person, period, parameters, counts_earnings) * in_family
    )


def is_within_fpg_limit(spm_unit, period, parameters, income, size, rate):
    """Whether yearly income doesn't exceed a rate of the poverty guideline.

    Iowa's limits change on July 1 (IAC 441-170.2(1)), so January to June use
    the previous year's guideline.
    """
    year = period.this_year
    guideline = fpg(
        size,
        spm_unit.household("state_group_str", year),
        year,
        parameters,
        year_lag=1 if period.start.month < 7 else 0,
    )
    limit_in_cents = np.floor(np.round(guideline * np.float64(rate) * 100, 4))
    return np.round(income * 100) <= limit_in_cents


def income_limit_rate(spm_unit, period, parameters, has_special_needs):
    """Return the income limit as a share of the poverty guideline.

    The limit depends on the care that a child needs (Iowa Code 237A.13(2)"a")
    and is higher for an enrolled family (237A.14(1)).
    """
    p = parameters(period).gov.states.ia.hhs.cca.income.fpl_rate
    return where(
        spm_unit("ia_cca_enrolled", period),
        where(has_special_needs, p.exit_special_needs, p.exit_basic),
        where(has_special_needs, p.initial_special_needs, p.initial_basic),
    )


def income_for_fpg_limit(spm_unit, period, parameters):
    """Annual countable income for the same family as ia_cca_family_size."""
    # Match the whole-unit fallback in ia_cca_countable_income, but sum
    # the original sources before converting to a monthly float.
    person = spm_unit.members
    year = period.this_year
    p = parameters(period).gov.states.ia.hhs.cca.income
    counts = (
        person("is_tax_unit_head_or_spouse", year)
        | (p.count_minor_parent_earnings & person("is_parent", year))
        | ~is_young(person, period, parameters)
    )
    whole_unit = spm_unit.sum(yearly_income(person, period, parameters, counts))
    return where(
        spm_unit("ia_cca_uses_family_rules", period),
        adults_yearly_income(spm_unit, period, parameters),
        whole_unit,
    )


def is_within_income_limit(spm_unit, period, parameters, has_special_needs):
    """Whether the income on the adults' application is within a care type's limit."""
    is_within_smi = spm_unit("ia_cca_countable_income", period) <= spm_unit(
        "ia_cca_smi", period
    )
    return is_within_fpg_limit(
        spm_unit,
        period,
        parameters,
        income_for_fpg_limit(spm_unit, period, parameters),
        spm_unit("ia_cca_family_size", period),
        income_limit_rate(spm_unit, period, parameters, has_special_needs),
    ) & (spm_unit("ia_cca_enrolled", period) | is_within_smi)
