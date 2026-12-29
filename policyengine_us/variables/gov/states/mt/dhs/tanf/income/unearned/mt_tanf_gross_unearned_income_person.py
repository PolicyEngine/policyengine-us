from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit._mt_tanf_case import (
    case_unearned_income,
    _on_ssi,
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
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501.12.23.pdf#page=2",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501-1Jan012018.pdf#page=1",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF603.1.pdf#page=1",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.406",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
        # The filing unit's income counts, not that of an adult outside it.
        unearned = case_unearned_income(person, period, sources)
        # Part of the income of a relative's spouse is deemed to the case.
        outside, deemed = outside_case(person, period, parameters)
        excluded = _on_ssi(person, period) | person("is_in_foster_care", period)
        return where(outside, deemed, where(excluded, 0, unearned))
