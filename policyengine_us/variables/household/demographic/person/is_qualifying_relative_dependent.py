from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    supplied_amount,
)


def entered_care_benefits(person, period, parameters):
    # IRC 129: use only a supplied taxable amount or Form 2441 line 26.
    # Computing the exclusion here would depend on this very test.
    name = "taxable_dependent_care_benefits"
    if name not in parameters(period).gov.irs.gross_income.sources:
        return person.filled_array(0.0)
    amount = supplied_amount(person, name, period)
    if amount is None:
        amount = person("taxable_dependent_care_benefits_reported", period)
    return max_(0, amount)


def meets_qualifying_relative_income_test(person, period, parameters, gross_income, income_limit):
    # IRC 152(d)(4) excludes only wages included in this income test.
    disabled = person("is_permanently_and_totally_disabled", period)
    workshop_pay = person("sheltered_workshop_pay", period)
    wages = person("irs_employment_income", period)
    excluded = where(disabled, max_(0, min_(workshop_pay, wages)), 0)
    benefits = entered_care_benefits(person, period, parameters)
    # Sums of float32 amounts can fall just short of an exact tie.
    tolerance = min_(2 * np.spacing(np.float32(income_limit)), 0.005)
    return gross_income + benefits - excluded - income_limit < -tolerance


class is_qualifying_relative_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Is a qualifying relative dependent"
    documentation = """
    A qualifying relative is a dependent under IRC 152(d). Requirements:
    1. Relationship test (related to the taxpayer, or lives with them all
       year as a member of the household)
    2. Gross income below the threshold
    3. Support test (the taxpayer provides over half of the person's support,
       or claims them under a multiple support agreement)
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

        # IRC 152(d)(2)(A)-(G) lists relatives, who can live anywhere.
        # Anyone else must share the filer's household for the whole year
        # (IRC 152(d)(2)(H)), so for more than half of it too.
        lived_with_filer_all_year = person(
            "lived_with_tax_filer_all_year", period
        ) & person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
        meets_relationship_test = (
            person("is_related_to_head_or_spouse", period) | lived_with_filer_all_year
        )

        # Gross income must be below the exemption amount per
        # IRC 152(d)(1)(B), which references IRC 151(d).
        gross_income = person("dependent_gross_income", period)
        income_limit = parameters(period).gov.irs.income.exemption.amount
        meets_income_test = meets_qualifying_relative_income_test(
            person, period, parameters, gross_income, income_limit
        )

        # IRC 152(d)(1)(C), which a multiple support agreement satisfies
        # under IRC 152(d)(3).
        meets_support_test = person(
            "tax_filer_provides_over_half_of_support", period
        ) | person("is_claimed_under_multiple_support_agreement", period)

        return (
            is_dependent
            & not_qualifying_child
            & meets_relationship_test
            & meets_income_test
            & meets_support_test
        )
