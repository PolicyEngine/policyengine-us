from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_income_limit import (
    msp_meets_income_limit,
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
        # Passing any tier's test qualifies. A state group can make a higher
        # tier's test stricter than a lower one's: Indiana adds an essential
        # person only under a standard that person's own income stays below.
        return (
            msp_meets_income_limit(person, period, parameters, "qmb")
            | msp_meets_income_limit(person, period, parameters, "slmb")
            | msp_meets_income_limit(person, period, parameters, "qi")
        )
