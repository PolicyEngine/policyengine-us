from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def annual_cents(population, name, year):
    return np.rint(population(name, year).astype(np.float64) * 100)


def gross_cents(person, period, parameters, kind):
    """Annual cents per person, using a monthly report when supplied."""
    monthly = f"tanf_gross_{kind}_income"
    reports = person.get_holder(monthly).get_input_periods(
        person.simulation.branch_name
    )
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    names = getattr(sources, kind, ())
    if period in reports or not names:
        reported = person(monthly, period).astype(np.float64)
        return np.rint(reported * 100) * MONTHS_IN_YEAR
    return sum(annual_cents(person, name, period.this_year) for name in names)


def outside_needy_family(person, period, children):
    """People beside a nonapplying relative who aren't in the needy family.

    A.R.S. § 46-101(16) and (17) count the dependent child, parents,
    nonparent relatives and their spouses. The household head's unmarried
    partner is left out only if every child who applies stands on the
    return of another adult, who is then taken for the relative. A child
    marked as unrelated to that adult keeps everybody in, because the
    partner may be the relative. A partner who is a parent, brother or
    sister of the applying child counts. The partner's own child goes with
    the partner, unless the child's ids show another tie.
    """
    year = period.this_year
    partner = person("is_unmarried_partner_of_household_head", year)
    if not np.any(partner):
        return partner
    filer = person("is_tax_unit_head_or_spouse", year) & ~children
    with_relative = person.tax_unit.any(filer & ~partner) & person(
        "is_related_to_head_or_spouse", year
    )
    unclear = person.spm_unit.any(children & ~with_relative)
    first, second = co_resident_parent_indices(person, year)
    parent = np.zeros(person.count, dtype=bool)
    for index in (first, second):
        parent[index[children & (index >= 0)]] = True
    # An id of an absent parent identifies siblings too.
    units = person.spm_unit.reference_entity.members_entity_id
    own_ids = (person("parent_1_id", year), person("parent_2_id", year))
    sibling = np.zeros(person.count, dtype=bool)
    for other in household_member_indices(person):
        applies = (other >= 0) & children[other] & (units[other] == units)
        for mine in own_ids:
            for theirs in own_ids:
                sibling |= applies & (mine != 0) & (mine == theirs[other])
    partner_out = partner & ~parent & ~sibling & ~unclear
    # A count of own children that no id explains may stand for this child.
    unexplained = person("own_children_in_household", year) > linked_child_count(
        person, year
    )
    settled = ~person.spm_unit.any(unexplained & ~partner_out)
    named = (first >= 0) | (second >= 0)
    for index in (first, second):
        named = named & ((index < 0) | (partner_out[index] & (units[index] == units)))
    return partner_out | (named & settled & ~children & ~sibling)


class az_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arizona TANF income eligible"
    definition_period = MONTH
    reference = (
        "https://www.azleg.gov/ars/46/00292.htm",
        "https://www.azleg.gov/ars/46/00101.htm",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R6-12-701",
    )
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("az_tanf_countable_income", period)
        monthly_fpg = spm_unit("spm_unit_fpg", period)
        payment_standard = spm_unit("az_tanf_payment_standard", period)

        # Test 1: Needy family test (income <= FPG rate * FPG)
        fpg_rate = spm_unit("az_tanf_fpg_rate", period)
        needy_family_test = countable_income <= fpg_rate * monthly_fpg
        # A.R.S. § 46-292(P)–(R). A nonapplying relative's income
        # enters only the family screen. Kinship foster cases are exempt.
        person = spm_unit.members
        children = person("az_tanf_child_only_payment_member", period)
        if np.any(children):
            # § 46-292(P)(2) tests gross income before any grant deductions.
            year = period.this_year
            counted = np.ones(person.count, dtype=bool)
            # A.A.C. R6-12-701(D), effective July 1, 2010.
            if (period.start.year, period.start.month) >= (2010, 7):
                counted = ~outside_needy_family(person, period, children)
            cents = gross_cents(person, period, parameters, "earned") + gross_cents(
                person, period, parameters, "unearned"
            )
            family_cents = spm_unit.sum(where(counted, cents, 0))
            annual_fpg = spm_unit("spm_unit_fpg", year).astype(np.float64)
            left_out = spm_unit.sum(~counted)
            if np.any(left_out > 0):
                size = spm_unit("spm_unit_size", year) - left_out
                state_group = spm_unit.household("state_group_str", year)
                smaller = fpg(size, state_group, year, parameters)
                annual_fpg = where(left_out > 0, smaller, annual_fpg).astype(np.float64)
            rate = parameters(period).gov.states.az.hhs.tanf.income.fpg_limit.non_parent
            limit_cents = np.floor(np.rint(annual_fpg * 100) * rate)
            foster = person("az_tanf_kinship_foster_child", period)
            foster_only = ~spm_unit.any(children & ~foster)
            needy_family_test = where(
                spm_unit.any(children),
                foster_only | (family_cents <= limit_cents),
                needy_family_test,
            )

        # Test 2: Payment standard test (income <= payment standard)
        payment_standard_test = countable_income <= payment_standard

        return needy_family_test & payment_standard_test
