from policyengine_us.model_api import *


class effective_share_of_care_and_support_costs_paid_by_tax_filer(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "/1"
    label = "Share of this person's care and support costs paid by the tax filer, from the figures entered"
    documentation = """
    The share read by the qualifying relative support test, Arizona's parents
    and grandparents exemption, and Idaho's aged or disabled credit and
    deduction. For each person it is:

    1. share_of_care_and_support_costs_paid_by_tax_filer, if above zero;
    2. otherwise care_and_support_payments_from_tax_filer divided by
       care_and_support_costs, if the costs are above zero;
    3. otherwise zero.

    If a person has both a share and dollar amounts, the share wins. A share
    of zero reads as not entered, so that person's dollar amounts apply.

    Enter the share or the dollar amounts, not this variable.
    """

    def formula(person, period, parameters):
        # Core stores a share entered for one person as an entry for everyone,
        # with zero for the others, so their dollar amounts are read again here
        # (https://github.com/PolicyEngine/policyengine-core/issues/810).
        share = person("share_of_care_and_support_costs_paid_by_tax_filer", period)
        payments = person("care_and_support_payments_from_tax_filer", period)
        costs = person("care_and_support_costs", period)
        share_from_amounts = np.zeros_like(costs)
        mask = costs > 0
        share_from_amounts[mask] = payments[mask] / costs[mask]
        return where(share > 0, share, share_from_amounts)
