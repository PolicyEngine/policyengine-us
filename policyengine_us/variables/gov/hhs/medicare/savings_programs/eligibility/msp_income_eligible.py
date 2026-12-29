from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_tier_limits import (
    msp_tier_limits,
)


class msp_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Medicare Savings Program income eligible"
    definition_period = MONTH
    reference = (
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396d#p",
        "https://www.law.cornell.edu/cfr/text/42/435.125",
    )

    def formula(person, period, parameters):
        qmb, slmb, qi = msp_tier_limits(person, period, parameters)
        return qmb | slmb | qi
