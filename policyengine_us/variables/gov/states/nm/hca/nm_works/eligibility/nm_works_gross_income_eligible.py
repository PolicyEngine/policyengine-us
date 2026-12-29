from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_benefit_group_member import (
    participating_size,
)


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
        size = spm_unit("spm_unit_size", period.this_year)
        pregnancy_only = spm_unit("nm_works_pregnancy_only", period)
        unit_size = where(pregnancy_only, size, participating_size(spm_unit, period))
        # Match tanf_fpg's October guideline year for a smaller child case.
        if np.any(unit_size != size):
            year = period.start.year - int(period.start.month < 10)
            guideline = parameters(f"{year}-10-01").gov.hhs.fpg
            state = spm_unit.household("state_group_str", period.this_year)
            first = guideline.first_person[state] / MONTHS_IN_YEAR
            extra = guideline.additional_person[state] / MONTHS_IN_YEAR
            fpg = where(unit_size == size, fpg, first + extra * (unit_size - 1))
        published_limit = p.amount.calc(max_(1, unit_size))
        published_limit += max_(unit_size - 8, 0) * p.additional_person
        limit = where(published_limit > 0, published_limit, fpg * p.rate)
        return (unit_size > 0) & (gross_income <= limit)
