from policyengine_us.model_api import *


class nm_works_gross_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works gross income eligible"
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0500.html"
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nm.hca.nm_works.income.gross_limit
        gross_income = spm_unit("nm_works_gross_income", period)
        fpg = spm_unit("tanf_fpg", period)
        unit_size = spm_unit("spm_unit_size", period.this_year)
        published_limit = p.amount.calc(unit_size)
        published_limit += max_(unit_size - 8, 0) * p.additional_person
        limit = where(published_limit > 0, published_limit, fpg * p.rate)
        return gross_income <= limit
