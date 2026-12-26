from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_income_limit import (
    msp_annual_income,
    msp_annual_income_limit,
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
        # Income eligible if under the QI threshold (135% FPL)
        # which is the highest threshold for standard MSP levels
        p = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income.qi
        # Use QI threshold (135% FPL) as the outer bound
        qi_income_limit = msp_annual_income_limit(
            person, period, parameters, p.fpl_limit
        )
        return msp_annual_income(person, period) < qi_income_limit
