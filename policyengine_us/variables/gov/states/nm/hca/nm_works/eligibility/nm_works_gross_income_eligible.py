from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.nm.hca.nm_works.income.nm_works_gross_income import (
    annual_gross_cents,
    source_cents,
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
        # No guideline is zero. Core stores a zero for a home that supplied
        # none beside another home's entry.
        fpg = spm_unit("tanf_fpg", period)
        entered = has_input_for_period(spm_unit.simulation, "tanf_fpg", period)
        stated = entered & (fpg > 0)
        size = spm_unit("spm_unit_size", period.this_year)
        unit_size = spm_unit("nm_works_benefit_group_size", period)
        # Match tanf_fpg's October guideline year for a smaller group.
        adjusted = (unit_size != size) | (fpg <= 0)
        if np.any(adjusted):
            year = period.start.year - int(period.start.month < 10)
            guideline = parameters(f"{year}-10-01").gov.hhs.fpg
            state = spm_unit.household("state_group_str", period.this_year)[adjusted]
            first = guideline.first_person[state] / MONTHS_IN_YEAR
            extra = guideline.additional_person[state] / MONTHS_IN_YEAR
            own = first + extra * (unit_size[adjusted] - 1)
            # A supplied guideline is for everybody at home.
            less = fpg[adjusted] - extra * (size - unit_size)[adjusted]
            # Preserve tanf_fpg's precision at the limit in every other unit.
            fpg = fpg.copy()
            fpg[adjusted] = where(stated[adjusted], less, own)
        published_limit = p.amount.calc(max_(1, unit_size))
        published_limit += max_(unit_size - 8, 0) * p.additional_person
        name = "nm_works_gross_income"
        if not np.any(published_limit > 0):
            gross_income = spm_unit(name, period)
            return (unit_size > 0) & (gross_income <= fpg * p.rate)

        # The cached monthly total may already have lost a cent.
        if has_input_for_period(spm_unit.simulation, name, period):
            cents = source_cents(spm_unit(name, period)) * MONTHS_IN_YEAR
        elif has_input_for_period(spm_unit.simulation, name, period.this_year):
            cents = source_cents(spm_unit(name, period.this_year))
        else:
            cents = annual_gross_cents(spm_unit, period, parameters)
        return (unit_size > 0) & (cents <= published_limit * MONTHS_IN_YEAR * 100)
