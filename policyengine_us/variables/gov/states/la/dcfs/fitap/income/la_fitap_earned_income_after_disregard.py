from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._farm_and_partnership_profit import (
    farm_and_partnership_profit,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class la_fitap_earned_income_after_disregard(Variable):
    value_type = float
    entity = Person
    label = "Louisiana FITAP earned income after disregard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-67-SS-III-1229",
        "https://public.powerdms.com/LADCFS/documents/399052",
    )
    defined_for = StateCode.LA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.dcfs.fitap.income.deductions
        year = period.this_year
        # B-620-44 treats monthly business profit as earnings before deductions.
        profit = farm_and_partnership_profit(person, year) / MONTHS_IN_YEAR
        parent = person("is_tax_unit_head_or_spouse", year)
        gross_earned = person("tanf_gross_earned_income", period) + parent * profit
        # LAC 67:III.1229(A)(2) includes a pupil who is a minor parent.
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        # B-620-9 requires full-time study. Another person's entry can
        # make an unreported full-time status read as false.
        part_time = reported(person, "is_full_time_student", year) & ~person(
            "is_full_time_student", year
        )
        pupil = (
            (each_age_in_month(person, period) < limit.non_student)
            & person("is_in_secondary_school", year)
            & ~part_time
        )
        gross_earned = where(pupil, 0, gross_earned)

        # Per LAC 67:III.1229.C:
        # 1. Apply $120 standard deduction
        # 2. Apply $900 time-limited deduction (6-month limit not modeled yet)
        after_standard = max_(gross_earned - p.standard, 0)
        return max_(after_standard - p.time_limited, 0)
