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
        "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.103",
        # PDF pages 2, 5
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF502.12.23.pdf#page=2",
        # Rule XV as proposed in December 1995 and adopted in January 1996
        "https://courts.mt.gov/external/mars/1995/1995%20Issue%20No.%2023.pdf#page=60",
        "https://courts.mt.gov/external/mars/1996/1996%20Issue%20No.%202.pdf#page=73",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
        # The filing unit's income counts, not that of an adult outside it.
        earned = add(person, period, sources.earned)
        outside, _ = outside_case(person, period, parameters)
        return where(outside | income_excluded(person, period), 0, earned)

    # Montana has left a pupil's earnings out since January 1996 (ARM 46.18.125,
    # now 37.78.415). The model's age limits for a child start in July 2009.
    def formula_2009_07_01(person, period, parameters):
        earnings = mt_tanf_gross_earned_income_person.formula(
            person, period, parameters
        )
        return where(attends_school(person, period), 0, earnings)
