from policyengine_us.model_api import *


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
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501-1Jan012018.pdf#page=1",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF501.12.23.pdf#page=2",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        excluded = receives_ssi | person("is_in_foster_care", period)
        return where(excluded, 0, add(person, period, sources.unearned))
