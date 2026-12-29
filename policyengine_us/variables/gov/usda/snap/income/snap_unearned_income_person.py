from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    counted_pay,
)


def excludes_account_interest(person, period, parameters):
    """Whether the person's state leaves account interest out of SNAP income."""
    # 7 CFR 273.9(c)(19): a state may exclude income its TANF or Medicaid
    # programs exclude. Ohio excludes "any interest income from savings or
    # other financial accounts" (Ohio Adm. Code 5101:4-4-13(I)(7)).
    # NOTE: interest_income also includes bond interest, which the model
    # does not separate from account interest, so all of it is excluded.
    state = person.household("state_code_str", period)
    excluded = parameters(period).gov.usda.snap.income.account_interest_excluded
    return excluded[state].astype(bool)


def unearned_source(person, period, source):
    amount = add(person, period, [source])
    if source == "total_unemployment_compensation":
        return counted_pay(person, period, "monthly_unemployment_compensation", amount)
    return amount


def calculated_unearned_income(person, period, parameters):
    """The person's counted unearned income, added up from its sources."""
    p = parameters(period).gov.usda.snap.income
    unearned = 0
    for source in p.sources.unearned:
        unearned = unearned + unearned_source(person, period, source)
    if "interest_income" not in p.sources.unearned:
        return unearned
    excluded = excludes_account_interest(person, period, parameters)
    return unearned - excluded * person("interest_income", period)


class snap_unearned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP unearned income per person"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(19)",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:4-4-13",
    )
    unit = USD

    def formula(person, period, parameters):
        return calculated_unearned_income(person, period, parameters)
