from policyengine_us.model_api import *


class is_qualifying_relative_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Is a qualifying relative dependent"
    documentation = """
    A qualifying relative is a dependent under IRC 152(d). Requirements:
    1. Relationship test (related to taxpayer or lives with them)
    2. Gross income below the threshold
    3. Support test (taxpayer provides over half of support - assumed)
    4. Not a qualifying child of anyone (per IRC 152(d)(1)(D))
    """
    definition_period = YEAR
    reference = [
        "https://uscode.house.gov/us/usc/t26/s152/#d",
        "https://www.irs.gov/publications/p501",
    ]

    def formula(person, period, parameters):
        is_dependent = person("is_tax_unit_dependent", period)
        # Per IRC 152(d)(1)(D), cannot be a qualifying child of anyone.
        not_qualifying_child = ~person("is_irs_qualifying_child", period)

        # Gross income must be below the exemption amount per
        # IRC 152(d)(1)(B), which references IRC 151(d).
        gross_income = person("dependent_gross_income", period)
        income_limit = parameters(period).gov.irs.income.exemption.amount
        # Compared to the cent: a stored total can be a fraction of a cent off.
        meets_income_test = np.round(gross_income - income_limit, 2) < 0

        return is_dependent & not_qualifying_child & meets_income_test
