from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_assistance_unit_fpg import (
    il_tanf_monthly_fpg,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_payment_eligible_requirements import (
    il_tanf_receives_ssi,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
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
        "Only social_security_disability and railroad_disability_benefits "
        "identify the parent's own disability payments from these programs. "
        "veterans_benefits does not show whether a payment rests on a 100% "
        "disability rating, and no input identifies Black Lung benefits."
    )
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15286",  # PM 08-01-07-c
        "https://www.dhs.state.il.us/page.aspx?item=15287",  # WAG 08-01-07-c
        "https://www.dhs.state.il.us/page.aspx?item=15888",  # PM 10-04-04
    )
    defined_for = StateCode.IL

    def formula_2018_10(person, period, parameters):
        # PM 04-01-00 lets a caretaker who isn't a parent stay out of the case, so
        # the comparison picks the larger grant for them.
        adult = person("il_tanf_adult_in_filing_unit", period)
        receives_ssi = il_tanf_receives_ssi(person, period)
        children = person.spm_unit.sum(person("il_tanf_payment_eligible_child", period))
        # Compare the larger payment first, then the smaller payment for
        # the remaining family.
        member = adult & person("il_tanf_payment_eligible_requirements", period)
        disability = il_tanf_own_disability_cents(person, period)
        rank = person.get_rank(person.spm_unit, -disability, condition=member)
        everybody = children + person.spm_unit.sum(member)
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


def il_tanf_has_unexplained_adult(person, period):
    """Whether any filing adult lacks a tax unit or parent link to a case child."""
    child = person("il_tanf_payment_eligible_child", period)
    named = np.zeros(person.count, dtype=bool)
    for index in co_resident_parent_indices(person, period):
        named[index[child & (index >= 0)]] = True
    tied = person.tax_unit.any(child) | named
    adult = person("il_tanf_adult_in_filing_unit", period)
    return person.spm_unit.any(adult & ~tied)


def il_tanf_is_not_a_parent(person, period):
    """Whether every case child names two parents and this person is neither."""
    year = period.this_year
    child = person("il_tanf_payment_eligible_child", period)
    names_two = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    return ~person.spm_unit.any(child & ~names_two) & (
        linked_child_count(person, year, child) == 0
    )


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
