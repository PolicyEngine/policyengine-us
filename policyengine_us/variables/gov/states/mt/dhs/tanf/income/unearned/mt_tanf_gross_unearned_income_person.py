from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit._mt_tanf_case import (
    deemed_to_case,
    outside_case,
)


class mt_tanf_gross_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = (
        "Montana Temporary Assistance for Needy Families (TANF) gross unearned income"
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501-1Jan012018.pdf#page=1",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF603.1.pdf#page=1",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.406",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
        # The filing unit's income counts, not that of an adult outside it.
        unearned = add(person, period, sources.unearned)
        # Part of the income of a relative's spouse is deemed to the case.
        outside = outside_case(person, period, parameters)
        return where(outside, deemed_to_case(person, period, parameters), unearned)
