from policyengine_us.model_api import *


def expenses_beyond_losses(person, period, parameters):
    """Reported expenses that positive business and rental amounts leave out."""
    expenses = max_(
        person("expenses_deducted_from_business_and_rental_income", period), 0
    )
    sources = parameters(period).gov.irs.gross_income.sources
    # Flooring each loss at zero already restores that much of the
    # expenses. Only restore the remainder for sources in gross income.
    losses = 0
    for source in (
        "self_employment_income",
        "sstb_self_employment_income",
        "partnership_s_corp_income",
        "farm_operations_income",
        "farm_rent_income",
        "rental_income",
    ):
        if source in sources:
            losses += max_(0, -person(source, period))
    return max_(expenses - losses, 0)


class dependent_gross_income_expense_add_back(Variable):
    value_type = float
    entity = Person
    label = "Expenses added back for the dependent gross income test"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/61#a_12",
        "https://www.law.cornell.edu/uscode/text/26/702#c",
        "https://www.law.cornell.edu/uscode/text/26/1366#c",
        "https://www.irs.gov/publications/p501",
    )

    def formula(person, period, parameters):
        dependent = ~person("is_tax_unit_head_or_spouse", period)
        return dependent * expenses_beyond_losses(person, period, parameters)
