from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_payment_eligible_requirements import (
    il_tanf_receives_ssi,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.income.unearned.il_tanf_gross_unearned_income import (
    il_tanf_hidden_disability,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class il_tanf_disability_excluded_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = (
        "Parent outside the Illinois TANF case because of SSI or a disability payment"
    )
    documentation = (
        "A parent receiving SSI or a disability payment above the difference "
        "between payment levels leaves the case when a child remains eligible. "
        "An adult whom both ids of every case child rule out as a parent is "
        "compared only if no parent is among the filing adults. "
        "Only social_security_disability and railroad_disability_benefits "
        "identify the parent's own disability payments from these programs. "
        "No input identifies a 100% veterans disability rating or Black Lung benefits."
    )
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15286",  # PM 08-01-07-c
        "https://www.dhs.state.il.us/page.aspx?item=15287",  # WAG 08-01-07-c
        "https://www.dhs.state.il.us/page.aspx?item=15888",  # PM 10-04-04
        "https://secure.ssa.gov/poms.nsf/lnx/0500830403CHI",  # 2013, county groups
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        # Before October 2018 the model compares no payment levels, so only
        # SSI takes a parent and the parent's income out of the case.
        child = person("il_tanf_payment_eligible_child", period)
        return (
            person("il_tanf_adult_in_filing_unit", period)
            & il_tanf_receives_ssi(person, period)
            & person.spm_unit.any(child)
            & ~il_tanf_has_unexplained_adult(person, period)
        )

    def formula_2018_10(person, period, parameters):
        adult = person("il_tanf_adult_in_filing_unit", period)
        receives_ssi = il_tanf_receives_ssi(person, period)
        children = person.spm_unit.sum(person("il_tanf_payment_eligible_child", period))
        member = adult & person("il_tanf_payment_eligible_requirements", period)
        everybody = children + person.spm_unit.sum(member)
        # PM 08-01-07-c compares parents. Without one, the same test decides
        # whether a caretaker joins the children.
        possible_parent = il_tanf_possible_parent(person, period)
        member = member & (
            possible_parent | ~person.spm_unit.any(adult & possible_parent)
        )
        # Compare the larger payment first, then the smaller payment for
        # the remaining family.
        disability = il_tanf_own_disability_cents(person, period)
        # Another person's entry of a Social Security total can hide the payment.
        hidden = il_tanf_hidden_disability(person, period.this_year)
        hidden = hidden * ~person("il_tanf_case_unknown", period)
        disability = disability + np.round(hidden * 100)
        rank = person.get_rank(person.spm_unit, -disability, condition=member)
        size = everybody - where(member, rank, 0)
        included, _ = il_tanf_whole_dollar_levels(person, period, parameters, size)
        family, children_alone = il_tanf_whole_dollar_levels(
            person, period, parameters, size - 1
        )
        excluded = where(size - 1 > children, family, children_alone)
        # With an adult unconnected to a case child, only exclude a parent
        # whose payment exhausts the level for the whole case.
        whole_case, _ = il_tanf_whole_dollar_levels(
            person, period, parameters, everybody
        )
        unexplained = il_tanf_has_unexplained_adult(person, period)
        year_cents = 100 * MONTHS_IN_YEAR
        above = where(
            unexplained,
            disability >= year_cents * whole_case,
            disability > year_cents * (included - excluded),
        )
        on_ssi = adult & receives_ssi & ~unexplained
        return (children > 0) & ((member & above) | on_ssi)


def il_tanf_possible_parent(person, period):
    """Whether each person may be a parent of a case child in the SPM unit.

    A child whose two ids name two people has no other parent. A blank id
    leaves it open whether any adult in the unit is the second parent.
    """
    year = period.this_year
    child = person("il_tanf_payment_eligible_child", period)
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    named = np.zeros(person.count, dtype=bool)
    units = person.spm_unit.reference_entity.members_entity_id
    for index in co_resident_parent_indices(person, year):
        # A child in another SPM unit belongs to a different TANF case.
        same_case = child & (index >= 0) & (units[index] == units)
        named[index[same_case]] = True
    return named | person.spm_unit.any(child & ~both_named)


def il_tanf_has_unexplained_adult(person, period):
    """Whether any filing adult lacks a tax unit or parent link to a case child."""
    child = person("il_tanf_payment_eligible_child", period)
    named = np.zeros(person.count, dtype=bool)
    for index in co_resident_parent_indices(person, period):
        named[index[child & (index >= 0)]] = True
    tied = person.tax_unit.any(child) | named
    adult = person("il_tanf_adult_in_filing_unit", period)
    return person.spm_unit.any(adult & ~tied)


def il_tanf_own_disability_cents(person, period):
    """Annual disability cents, limited to the total counted for each source."""
    cents = 0
    for part, whole in (
        ("social_security_disability", "social_security"),
        ("railroad_disability_benefits", "railroad_benefits"),
    ):
        paid = [
            np.round(np.asarray(person(name, period.this_year), dtype=np.float64) * 100)
            for name in (part, whole)
        ]
        cents = cents + max_(min_(paid[0], paid[1]), 0)
    return cents


def il_tanf_whole_dollar_levels(population, period, parameters, size):
    """Payment levels for a family of this size and for as many children alone."""
    p = parameters(period).gov.states.il.dhs.tanf.payment_level
    published = p.initial_eligibility_amount.calc(size)
    fpg = il_tanf_monthly_fpg(population, period, parameters, size)
    family = where(published > 0, published, np.floor(p.rate * fpg + 0.5))
    children_alone = np.floor(p.child_only_rate * family + 0.5)
    # WAG 25-03-05 lists a separate four-child amount from October 2026.
    if period.start.date >= date(2026, 10, 1):
        children_alone = where(
            (size == 4) & (p.four_child_amount > 0),
            p.four_child_amount,
            children_alone,
        )
    return family, children_alone
