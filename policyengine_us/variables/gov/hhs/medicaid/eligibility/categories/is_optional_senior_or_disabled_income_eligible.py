from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._couple_standard import (
    spouses_sum,
)


class is_optional_senior_or_disabled_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = (
        "Income eligibility for a state's optional Medicaid pathway for seniors "
        "or people with disabilities"
    )
    documentation = (
        "True if the countable income of the individual, or of the married "
        "couple living together, after the state-specific "
        "income disregard does not exceed the income limit that the state sets "
        "for its optional pathway for aged, blind, or disabled individuals who "
        "are not otherwise SSI-eligible. The limits are income maxima, so "
        "income exactly equal to the limit qualifies, except in states whose "
        "rules require income below the limit (Idaho and Oregon). Alaska first "
        "rounds monthly income to the nearest dollar."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396a/#m",
        "https://ch461rules.odhs.oregon.gov/rules/461-155-0250.pdf#page=1",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=39",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.40.350&secEnd=7.40.350",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.100.400&secEnd=7.100.400",
    )

    def formula(person, period, parameters):
        personal_income = person(
            "medicaid_optional_senior_or_disabled_countable_income", period
        )
        # SSI financial responsibility rules (42 CFR 435.602): the unit is
        # the individual or the married couple, not the tax filing unit. A
        # default marital unit of more than two people adds only the spouse.
        income = where(
            person("medicaid_optional_senior_or_disabled_uses_couple_standard", period),
            spouses_sum(person, period, personal_income),
            personal_income,
        )
        income_limit = person(
            "medicaid_optional_senior_or_disabled_income_limit", period
        )
        state = person.household("state_code_str", period)
        # Alaska adds the month's countable income and rounds the total "to the
        # nearest dollar" (7 AAC 40.350(3), applied by 7 AAC 100.400(a)(19)).
        # Fixing the cents first keeps an exact half dollar rounding up.
        monthly_income = np.round(income / MONTHS_IN_YEAR, 2)
        whole_dollar_income = np.floor(monthly_income + 0.5) * MONTHS_IN_YEAR
        income = where(state == "AK", whole_dollar_income, income)
        # Most states cover income at or below the limit; Idaho requires
        # allowances that "are more than their income" (IDAPA 16.03.05.500)
        # and Oregon adjusted income "below the standard" (OAR 461-155-0250(3)).
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income.limit
        below_only = p.requires_income_below_limit[state].astype(bool)
        return where(below_only, income < income_limit, income <= income_limit)
