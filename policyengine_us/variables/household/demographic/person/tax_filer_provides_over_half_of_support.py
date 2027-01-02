from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._support_figures import (
    support_figures,
)


class tax_filer_provides_over_half_of_support(Variable):
    value_type = bool
    entity = Person
    label = "Tax filer provides over half of this person's support"
    definition_period = YEAR
    # The default is the answer for someone with no figures. It's also what the
    # others get when this variable is entered for one person only
    # (https://github.com/PolicyEngine/policyengine-core/issues/810).
    default_value = True
    documentation = """
    Whether the tax filer provides over half of this person's support for the
    year, as IRC 152(d)(1)(C) requires for a qualifying relative.

    Enter care_and_support_payments_from_tax_filer and care_and_support_costs,
    or their ratio, share_of_care_and_support_costs_paid_by_tax_filer. The
    costs are support from every source, including the person's own money spent
    on it, but not the scholarships of a filer's child who is a student (IRC
    152(f)(5)). If only the filer's payments are entered, the model compares
    them with estimated_care_and_support_costs for the year they were entered
    for, so enter the state and any tuition for that year too. If a person has
    both a share and dollar amounts, a share above zero wins.

    The dollar amounts are those of the latest year, up to this one, in which
    the person has a payment or a cost above zero. Both come from that year,
    so enter the payment and the costs together.

    If no support figure is entered, the model treats the test as met. The
    estimate says what support costs, not who pays for it. The person's
    income doesn't say either, because money they save isn't support. A share
    of zero reads as not entered, because zero is also what the model holds
    for someone whose share is left blank. If the filer provides nothing,
    enter the costs and leave the payment out or at zero.

    A person claimed under a multiple support agreement
    (is_claimed_under_multiple_support_agreement) doesn't meet the test,
    whatever figures are entered, because an agreement applies only when no
    one provides over half.

    Enter the figures, not this variable. Core stores an entry for one person
    as an entry for everyone in the simulation, so the others would get the
    default instead of a calculation.

    For a child whose custodial parent released the claim to the filer, leave
    the figures out. IRC 152(e) doesn't ask for the filer's own share to be
    over half.
    """
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/152#d_1_C",
        "https://www.law.cornell.edu/uscode/text/26/152#d_3_A",
        "https://www.law.cornell.edu/uscode/text/26/152#e",
        "https://www.law.cornell.edu/cfr/text/26/1.152-1#a_2",
        # PDF pages 19-21
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=19",
    )

    def formula(person, period, parameters):
        return provides_over_half_from_figures(person, period, parameters)


def provides_over_half_from_figures(person, period, parameters):
    threshold = parameters(period).gov.irs.dependent.support_share
    share = person(
        "effective_share_of_care_and_support_costs_paid_by_tax_filer", period
    )
    payments, costs, sources = support_figures(person, period)
    # IRC 152(d)(3)(A): an agreement needs that no one person contributed
    # over half, so an estimate of the costs can't show that the filer did.
    under_agreement = person("is_claimed_under_multiple_support_agreement", period)
    has_figures = (share > 0) | (payments > 0) | (costs > 0)
    over_half = share > threshold
    # Payments without costs are compared with the estimate for the year
    # they were entered for. It's worked out only for a year somebody needs
    # it for, because the poverty guidelines start in 1992.
    needs_estimate = (share <= 0) & (costs <= 0) & ~under_agreement
    for year, from_year in sources:
        compare = needs_estimate & from_year
        if compare.any():
            estimate = person("estimated_care_and_support_costs", year)
            over_half = where(compare, payments > threshold * estimate, over_half)
    return (~has_figures | over_half) & ~under_agreement
