from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.household.demographic.person._support_figures import (
    share_from_amounts,
    support_figures,
)


class effective_share_of_care_and_support_costs_paid_by_tax_filer(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "/1"
    label = "Share of this person's care and support costs paid by the tax filer, from the figures entered"
    documentation = """
    The share read by the qualifying relative support test, Medicare Extra Help
    family size, Arizona's parents and grandparents exemption, and Idaho's aged
    or disabled credit and deduction. For each person it is:

    1. share_of_care_and_support_costs_paid_by_tax_filer, if one above zero is
       entered for this year;
    2. otherwise care_and_support_payments_from_tax_filer divided by
       care_and_support_costs, if the costs are above zero;
    3. otherwise zero.

    Both dollar amounts come from the same year: the latest, up to this one,
    in which the person has a payment or a cost above zero. An older payment
    is never set against newer costs, and nobody's entry changes anybody
    else's share.

    If a person has both a share and dollar amounts, the share wins. A share
    of zero reads as not entered, so that person's dollar amounts apply.

    Enter the share or the dollar amounts, not this variable.
    """

    def formula(person, period, parameters):
        payments, costs, _ = support_figures(person, period)
        from_amounts = share_from_amounts(payments, costs)
        # Only an entered share counts. The calculated one is from_amounts.
        entered = annual_input(
            person, period, "share_of_care_and_support_costs_paid_by_tax_filer"
        )
        if entered is None:
            return from_amounts
        # Core stores a share entered for one person as an entry for everyone,
        # with zero for the others, so their dollar amounts still apply
        # (https://github.com/PolicyEngine/policyengine-core/issues/810).
        return where(entered > 0, entered, from_amounts)
