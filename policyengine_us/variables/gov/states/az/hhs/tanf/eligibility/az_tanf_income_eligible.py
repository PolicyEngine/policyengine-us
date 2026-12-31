from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
    possible_parent,
)


def annual_cents(population, name, year):
    return np.rint(population(name, year).astype(np.float64) * 100)


def gross_cents(person, period, parameters, kind):
    """Annual cents per person, using their own monthly report when supplied."""
    monthly = f"tanf_gross_{kind}_income"
    sources = parameters(period).gov.hhs.tanf.cash.income.sources
    names = getattr(sources, kind, ())
    annual = sum(annual_cents(person, name, period.this_year) for name in names)
    # One person's report makes Core store zero for everybody without one.
    own_report = reported(person, monthly, period)
    if names and not np.any(own_report):
        return annual
    report = np.rint(person(monthly, period).astype(np.float64) * 100)
    return where(own_report | (not names), report * MONTHS_IN_YEAR, annual)


def outside_needy_family(person, period, children):
    """The household head's unmarried partner, and others who may be outside too.

    A.R.S. § 46-101(16) counts the dependent child, parents, nonparent
    relatives and their spouses. The adult who claims a child who applies is
    taken for the relative. A partner with a parent ID, a grandchild in their
    care or a child at home may be a relative too, unless that child's own IDs
    name the partner and the child is neither on the relative's return nor a
    parent. Anybody else who isn't on the relative's return may be the
    partner's family or the couple's own child. A kinship foster child's aid
    doesn't depend on the family (§ 46-292(R)), so a home with one keeps
    everybody in until the two grants are separate.
    """
    year = period.this_year
    partner = person("is_unmarried_partner_of_household_head", year)
    if not np.any(partner):
        return partner, partner
    filer = person("is_tax_unit_head_or_spouse", year) & ~children & ~partner
    foster = person("az_tanf_kinship_foster_child", period)
    with_relative = (
        person.tax_unit.any(filer)
        & person.tax_unit.any(children)
        & person("is_related_to_head_or_spouse", year)
        & ~foster
    )
    unclear = person.spm_unit.any((children | foster) & ~with_relative)
    may_have_child = possible_parent(person, year)
    parent = may_have_child | (linked_child_count(person, year) > 0)
    possible_relative = (
        may_have_child
        | (linked_child_count(person, year, with_relative | parent) > 0)
        | has_parent_ids(person, year)
        | person("is_grandparent_raising_grandchild", year)
    )
    partner = partner & ~possible_relative & ~unclear
    others = person.spm_unit.any(partner) & ~partner & ~with_relative
    return partner, others


def within_gross_limit(spm_unit, period, parameters, cents, no_income, no_place):
    """The § 46-292(P)(2) test without some people's income or place in the family."""
    year = period.this_year
    family_cents = spm_unit.sum(where(no_income, 0, cents))
    annual_fpg = spm_unit("spm_unit_fpg", year).astype(np.float64)
    left_out = spm_unit.sum(no_place)
    if np.any(left_out > 0):
        size = spm_unit("spm_unit_size", year) - left_out
        state_group = spm_unit.household("state_group_str", year)
        smaller = fpg(size, state_group, year, parameters)
        annual_fpg = where(left_out > 0, smaller, annual_fpg).astype(np.float64)
    rate = parameters(period).gov.states.az.hhs.tanf.income.fpg_limit.non_parent
    return family_cents <= np.floor(np.rint(annual_fpg * 100) * rate)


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
            cents = gross_cents(person, period, parameters, "earned") + gross_cents(
                person, period, parameters, "unearned"
            )
            gross_test = spm_unit, period, parameters, cents
            nobody = np.zeros(person.count, dtype=bool)
            within = within_gross_limit(*gross_test, nobody, nobody)
            # A.A.C. R6-12-701(D), effective July 1, 2010.
            if (period.start.year, period.start.month) >= (2010, 7):
                partner, others = outside_needy_family(person, period, children)
                if np.any(partner):
                    # The partner is left out if the result is the same whoever
                    # of the others belongs to the family: with their places but
                    # not their income, and with their income but not their places.
                    most = partner | others
                    best = within_gross_limit(*gross_test, most, partner)
                    worst = within_gross_limit(*gross_test, partner, most)
                    within = where(best == worst, best, within)
            foster = person("az_tanf_kinship_foster_child", period)
            foster_only = ~spm_unit.any(children & ~foster)
            needy_family_test = where(
                spm_unit.any(children),
                foster_only | within,
                needy_family_test,
            )

        # Test 2: Payment standard test (income <= payment standard)
        payment_standard_test = countable_income <= payment_standard

        return needy_family_test & payment_standard_test
