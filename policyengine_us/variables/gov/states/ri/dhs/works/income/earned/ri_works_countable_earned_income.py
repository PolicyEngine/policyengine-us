from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    is_dependent_child_in_case,
    is_ri_works_caregiver,
)


class ri_works_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Rhode Island Works countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-10.htm",
        # PDF pages 107-109, 113
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=107",
    )
    defined_for = StateCode.RI

    def formula(spm_unit, period, parameters):
        # Per 218-RICR-20-00-2.15: $525 + 50% disregard applies per earner
        person = spm_unit.members
        earned_income = person("ri_works_earned_income_after_disregard_person", period)
        excluded_for_ssi = person("ri_works_excluded_for_ssi", period)
        earned_after_disregard = spm_unit.sum(where(excluded_for_ssi, 0, earned_income))
        # Per 218-RICR-20-00-2.15.5(B)(2): Dependent care deduction
        dependent_care = spm_unit("ri_works_dependent_care_deduction", period)
        return max_(earned_after_disregard - dependent_care, 0)

    def formula_2008_07_01(spm_unit, period, parameters):
        # Count earnings of assistance unit members and non-SSI legally
        # responsible parents/caregivers (e.g., immigration-ineligible parents),
        # excluding aged-out adult siblings outside the assistance unit.
        person = spm_unit.members
        p = parameters(period).gov.states.ri.dhs.works.income
        child = is_dependent_child_in_case(person, period, p.dependent_child_age_limit)
        caregiver = is_ri_works_caregiver(person, period, child)
        member = person("ri_works_assistance_unit_member", period)
        if (period.start.year, period.start.month) >= (2008, 10):
            excluded_for_ssi = person("ri_works_excluded_for_ssi", period)
        else:
            excluded_for_ssi = person("receives_ssi", period) | (
                person("ssi", period) > 0
            )
        explicitly_excluded = person(
            "ri_works_is_excluded_from_assistance_unit", period
        )
        counts_earnings = member | (
            caregiver & ~excluded_for_ssi & ~explicitly_excluded
        )
        earned_income = person("ri_works_earned_income_after_disregard_person", period)
        earned_after_disregard = spm_unit.sum(where(counts_earnings, earned_income, 0))
        dependent_care = spm_unit("ri_works_dependent_care_deduction", period)
        return max_(earned_after_disregard - dependent_care, 0)
