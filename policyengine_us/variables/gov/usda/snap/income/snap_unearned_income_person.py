from policyengine_us.model_api import *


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
        p = parameters(period).gov.usda.snap.income
        unearned = add(person, period, p.sources.unearned)
        # 7 CFR 273.9(c)(19): a state may exclude income its TANF or Medicaid
        # programs exclude. Ohio excludes "any interest income from savings or
        # other financial accounts" (Ohio Adm. Code 5101:4-4-13(I)(7)).
        # NOTE: interest_income also includes bond interest, which the model
        # does not separate from account interest, so all of it is excluded.
        state = person.household("state_code_str", period)
        excluded = p.account_interest_excluded[state]
        interest = person("interest_income", period)
        counted_interest = interest if "interest_income" in p.sources.unearned else 0
        return unearned - excluded * counted_interest
