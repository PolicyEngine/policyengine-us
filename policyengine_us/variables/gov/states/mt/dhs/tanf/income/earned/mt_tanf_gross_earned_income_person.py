from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit._mt_tanf_case import (
    attends_school,
    income_excluded,
    outside_case,
)


class mt_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Montana Temporary Assistance for Needy Families (TANF) gross earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501.12.23.pdf#page=2",
        "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.415",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.415",
        "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.103",
        # PDF pages 2, 5
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF502.12.23.pdf#page=2",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
        # The filing unit's income counts, not that of an adult outside it.
        earned = add(person, period, sources.earned)
        outside, _ = outside_case(person, period, parameters)
        return where(outside | income_excluded(person, period), 0, earned)

    # ARM 37.78.415(2)(a) has excluded pupil earnings since November 27, 2008.
    # The program's modeled age limits start in July 2009.
    def formula_2009_07_01(person, period, parameters):
        earnings = mt_tanf_gross_earned_income_person.formula(
            person, period, parameters
        )
        return where(attends_school(person, period), 0, earnings)
