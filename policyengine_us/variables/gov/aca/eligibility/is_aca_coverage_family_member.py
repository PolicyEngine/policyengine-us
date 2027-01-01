from policyengine_us.model_api import *


def in_ptc_coverage_family(person, year):
    """Tax family members whose premiums the premium tax credit counts.

    26 U.S.C. 36B(e)(1)(A) takes the premiums of someone whose immigration
    status bars the credit out of both the selected plan's premium and the
    benchmark. The model's own enrollment already tests that status, so only a
    supplied payer or enrollee can lack it, and the test runs only then.
    """
    member = person("is_aca_tax_family_member", year)
    supplied = any(
        has_input_for_period(person.simulation, name, year)
        for name in ("pays_aca_premium", "is_aca_marketplace_enrollee")
    )
    if supplied:
        member = member & person("is_aca_ptc_immigration_status_eligible", year)
    return member


def pays_premium_in_ptc_coverage_family(person, year, parameters):
    """Whether the benchmark for the premium tax credit charges a premium for
    this person: everyone who pays one on the policy (pays_aca_premium), and a
    child whose place older children outside the coverage family take.

    A policy charges its three oldest children (45 CFR 147.102(c)(1)). The
    benchmark ranks the coverage family's children among themselves (26 CFR
    1.36B-3(f)), so it can charge a child for whom the policy doesn't.
    """
    pays = person("pays_aca_premium", year)
    p = parameters(year).gov.aca
    age = person("age", year)
    family_child = (
        in_ptc_coverage_family(person, year)
        & person("is_aca_marketplace_enrollee", year)
        & (age <= p.slcsp.max_child_age)
    )
    over_limit = family_child & (person("aca_child_index", year) > p.max_child_count)
    if not over_limit.any():
        return pays
    family_rank = person.get_rank(person.tax_unit, -age, condition=family_child)
    return pays | (over_limit & (family_rank < p.max_child_count))


class is_aca_coverage_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the premium tax credit coverage family"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/26/1.36B-3#b_2",
        "https://uscode.house.gov/us/usc/t26/s36B/#e-1-A",
    )
    documentation = (
        "A Marketplace enrollee (is_aca_marketplace_enrollee) who is in the "
        "premium tax credit tax family. 26 CFR 1.36B-3(b)(2) defines the "
        "coverage family as the members of the taxpayer's family for whom the "
        "month is a coverage month, and the benchmark plan in 1.36B-3(f) is "
        "the one offered to the coverage family. An enrollee who can be "
        "claimed on another return buys a plan but is not in it, and neither "
        "is one whose immigration status bars the credit (26 U.S.C. "
        "36B(e)(1)(A))."
    )

    def formula(person, period, parameters):
        enrolled = person("is_aca_marketplace_enrollee", period)
        return enrolled & in_ptc_coverage_family(person, period)
