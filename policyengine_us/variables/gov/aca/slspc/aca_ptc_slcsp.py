from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.is_aca_coverage_family_member import (
    in_ptc_coverage_family,
)
from policyengine_us.variables.gov.aca.slspc.is_aca_family_tier_dependent_child import (
    family_tier_child_condition_for_enrollee,
)
from policyengine_us.variables.gov.aca.slspc.slcsp_family_tier_category import (
    coverage_family_tier_enrollees,
    family_tier_category,
)
from policyengine_us.variables.gov.aca.slspc.slcsp_family_tier_multiplier import (
    family_tier_multiplier,
)


def benchmark_premium(tax_unit, period, parameters, group, enrolled):
    """Monthly second-lowest-cost silver premium for the enrollees of one
    family on the return.

    `group` marks the family's members and `enrolled` the Marketplace
    enrollees (person-level boolean arrays). Children are ranked within the
    family, so only its three oldest children add an age-rated premium (45 CFR
    147.102(c)(1)); in family-tier states the tier is the family's own, over
    the same enrollees.
    """
    person = tax_unit.members
    p = parameters(period).gov.aca
    age = person("age", period.this_year)
    is_child = age <= p.slcsp.max_child_age
    child_rank = person.get_rank(tax_unit, -age, condition=group & enrolled & is_child)
    charged = group & enrolled & (~is_child | (child_rank < p.max_child_count))
    amount = person("slcsp_age_curve_amount_person_uncapped", period)
    age_curve = tax_unit.sum(charged * amount)
    tier_enrolled = group & enrolled
    child = family_tier_child_condition_for_enrollee(person, period, parameters)
    category = family_tier_category(tax_unit, period, parameters, tier_enrolled, child)
    tier_multiplier = family_tier_multiplier(
        tax_unit, period, parameters, category, tier_enrolled, child
    )
    family_tier = where(
        tax_unit("slcsp_family_tier_applies", period),
        tax_unit.household("slcsp_age_0", period) * tier_multiplier,
        0,
    )
    return age_curve + family_tier


def coverage_family_benchmark(
    tax_unit, period, parameters, member, enrolled, policy_enrollees
):
    """Monthly benchmark of the coverage family when the policy also covers
    enrollees outside it.

    A supplied slcsp is the price of the whole policy. It is kept, and the
    coverage family gets its part in proportion to the model's own prices of
    the family and of the policy. The policy has everyone in
    `policy_enrollees`, which in Vermont can be more than the supplied payers
    in `enrolled`. Where a tax unit has no supplied amount (zero), the model's
    own price of the family stands.
    """
    modeled = benchmark_premium(tax_unit, period, parameters, member, enrolled)
    if not has_input_for_period(tax_unit.simulation, "slcsp", period):
        return modeled
    supplied = tax_unit("slcsp", period)
    policy = benchmark_premium(
        tax_unit, period, parameters, policy_enrollees, policy_enrollees
    )
    share = np.divide(modeled, policy, out=np.zeros_like(policy), where=policy > 0)
    return where(supplied > 0, supplied * share, modeled)


class aca_ptc_slcsp(Variable):
    value_type = float
    entity = TaxUnit
    label = "Benchmark silver-plan premium for the premium tax credit"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#b-3-B",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-3#f",
    )
    documentation = (
        "The second-lowest-cost silver plan premium offered to the coverage "
        "family (26 CFR 1.36B-3(f)): the Marketplace enrollees who are in the "
        "premium tax credit tax family. When every enrollee on the return is "
        "in it, this is slcsp itself, read directly so a supplied slcsp "
        "carries through. When an enrollee is not (one who can be claimed on "
        "another return, a dependent of a return with such a filer, or a "
        "supplied payer whose immigration status bars the credit), the "
        "coverage family is priced on its own: age-curve premiums with its "
        "children ranked among themselves, so its three oldest children are "
        "charged, or, where family tiers apply, its own tier. slcsp keeps "
        "every enrollee, since everyone still buys a plan. In Vermont a "
        "supplied pays_aca_premium selects the enrollees, as it does for slcsp, "
        "and slcsp is reused only when neither those payers nor the "
        "Marketplace enrollees include anyone outside the coverage family. A "
        "supplied slcsp stands for the people the model finds enrolled. If "
        "some of them are outside the coverage family, the family's benchmark "
        "is its share of that amount, in proportion to the model's own prices."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        member = in_ptc_coverage_family(person, period.this_year)
        # Every possible enrollee belongs to the coverage family, so a
        # supplied benchmark carries through without deriving enrollment.
        if member.all():
            return tax_unit("slcsp", period)
        enrolled = coverage_family_tier_enrollees(person, period)
        # slcsp prices the whole policy, which can differ from the coverage
        # family whenever either set of enrollees reaches outside the tax
        # family: Vermont's supplied payers, which slcsp counts, or the
        # Marketplace enrollees, which a supplied slcsp may cover.
        marketplace = person("is_aca_marketplace_enrollee", period.this_year)
        policy_enrollees = enrolled | marketplace
        every_enrollee_covered = ~tax_unit.any(policy_enrollees & ~member)
        if every_enrollee_covered.all():
            return tax_unit("slcsp", period)
        return where(
            every_enrollee_covered,
            tax_unit("slcsp", period),
            coverage_family_benchmark(
                tax_unit, period, parameters, member, enrolled, policy_enrollees
            ),
        )
