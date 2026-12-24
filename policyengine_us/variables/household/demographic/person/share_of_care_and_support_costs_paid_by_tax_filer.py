from policyengine_us.model_api import *


class share_of_care_and_support_costs_paid_by_tax_filer(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "The percentage of care and support costs of a senior paid by the tax filer"
    documentation = """
    Enter this share, or enter care_and_support_payments_from_tax_filer and
    care_and_support_costs. If a person has both, a share above zero wins. A
    share of zero reads as not entered. If the filer pays nothing, enter the
    costs without a payment. A share counts only for the year it is entered
    for. Dollar amounts carry into later years, unless someone else in the
    simulation has the same amount entered for a later year.

    Formulas should read
    effective_share_of_care_and_support_costs_paid_by_tax_filer instead. When
    this share is entered for one person, it is zero for everyone else, even
    those with dollar amounts.
    """

    def formula(person, period, parameters):
        care_and_support_payment = person(
            "care_and_support_payments_from_tax_filer", period
        )
        care_and_support_costs = person("care_and_support_costs", period)
        support_payment_ratio = np.zeros_like(care_and_support_costs)
        mask = care_and_support_costs != 0
        support_payment_ratio[mask] = (
            care_and_support_payment[mask] / care_and_support_costs[mask]
        )
        return support_payment_ratio
