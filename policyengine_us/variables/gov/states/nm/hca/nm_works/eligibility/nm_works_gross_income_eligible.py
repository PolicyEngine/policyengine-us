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
        unit_size = spm_unit("nm_works_benefit_group_size", period)
        # TANF uses the guidelines in force at the start of the federal
        # fiscal year. Adjust its household guideline for excluded members.
        size = spm_unit("spm_unit_size", period.this_year)
        year = period.start.year - (period.start.month < 10)
        guideline = parameters(f"{year}-10-01").gov.hhs.fpg
        group = spm_unit.household("state_group_str", period.this_year)
        additional = guideline.additional_person[group] / MONTHS_IN_YEAR
        own_fpg = guideline.first_person[group] / MONTHS_IN_YEAR
        own_fpg = own_fpg + additional * (size - 1)
        # No guideline is zero. Core stores a zero for a home that supplied
        # none beside another home's entry.
        fpg = spm_unit("tanf_fpg", period)
        fpg = where(fpg > 0, fpg, own_fpg) - additional * (size - unit_size)
        published_limit = p.amount.calc(unit_size)
        published_limit += max_(unit_size - 8, 0) * p.additional_person
        limit = where(published_limit > 0, published_limit, fpg * p.rate)
        return (unit_size > 0) & (gross_income <= limit)
