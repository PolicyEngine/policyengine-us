from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._support_figures import (
    share_from_amounts,
    support_figures,
)


class share_of_care_and_support_costs_paid_by_tax_filer(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "The percentage of care and support costs of a senior paid by the tax filer"
    documentation = """
    Enter this share, or enter care_and_support_payments_from_tax_filer and
    care_and_support_costs. If a person has both, a share above zero wins. A
    share of zero reads as not entered. If the filer pays nothing, enter the
    costs and leave the payment out or at zero.

    A share counts only for the year it is entered for. Dollar amounts stay in
    effect in later years until that person has a payment or a cost above zero
    entered for a later year. That year's figures then replace both, so enter
    the payment and the costs together.

    Formulas should read
    effective_share_of_care_and_support_costs_paid_by_tax_filer instead. When
    this share is entered for one person, it is zero for everyone else, even
    those with dollar amounts.
    """

    def formula(person, period, parameters):
        payments, costs, _ = support_figures(person, period)
        return share_from_amounts(payments, costs)
