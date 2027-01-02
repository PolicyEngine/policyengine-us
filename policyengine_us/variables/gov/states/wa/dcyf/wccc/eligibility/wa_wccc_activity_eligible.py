from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_is_outside_family import (
    outside_family,
)


class wa_wccc_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Activity eligible for Washington WCCC"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0003",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0040",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0045",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.814",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # Self-employment, including farming, counts regardless of profitability,
        # so either a profit or a loss indicates work.
        employment_income = person("employment_income", period.this_year)
        self_employment_income = person("self_employment_income", period.this_year)
        farm_income = person("farm_operations_income", period.this_year)
        has_work_activity = (
            (employment_income > 0)
            | (self_employment_income != 0)
            | (farm_income != 0)
            | (person("sstb_self_employment_income", period.this_year) != 0)
        )
        is_student = person("is_full_time_student", period.this_year)
        # WAC 110-15-0040 and RCW 43.216.814(1) qualify K-12 attendance as an
        # approved activity for teen parents. WAC 110-15-0020(2)(b) waives the
        # approved-activity requirement for parents who are medically
        # incapacitated.
        is_in_k12 = person("is_in_k12_school", period.this_year)
        is_disabled = person("is_disabled", period.this_year)
        individually_eligible = (
            has_work_activity
            | is_in_k12
            | is_disabled
            | person("wa_wccc_high_school_parent", period)
        )
        # RCW 43.216.814(2) approves equivalency training through age 21. A
        # relative who isn't the parent needs no activity at all.
        if period.start.year >= FIRST_MODELED_YEAR:
            # The start date and the age limit have no value before then.
            p = parameters(period).gov.states.wa.dcyf.wccc
            limit = p.eligibility.income.equivalency_age_limit
            secondary = person("is_in_secondary_school", period.this_year)
            within_limit = person("age", period.this_year) <= limit
            in_training = secondary & within_limit
            # WAC 110-15-0045(1)(c) and 110-15-0040. A separate work
            # or training program can qualify a student over 21.
            year = period.this_year
            hours = person("wa_wccc_approved_activity_hours", period)
            weekly = person("weekly_hours_worked_before_lsr", year)
            in_program = (
                any_month(
                    person,
                    year,
                    ["is_in_work_program", "is_snap_work_program_participant"],
                )
                | (
                    person("is_complying_with_tanf_work_requirements", period)
                    & (hours != 0)
                )
                | (person("weekly_snap_work_program_hours", year) > 0)
                | person("is_snap_workfare_participant", year)
                | person("is_snap_employment_training_or_work_incentive_student", year)
                | (hours > 0)
                | (weekly >= 20)
                | (person("is_federal_work_study_participant", year) & (weekly >= 16))
            )
            # WAC 110-15-0045(2)(a)(i). Equivalency attendance also sets
            # full-time status, but that cannot extend the age exemption.
            is_student = is_student & (
                ~secondary
                | within_limit
                | person("is_full_time_college_student", period.this_year)
                | in_program
            )
            individually_eligible |= p.copay.equivalency_waiver_applies & in_training
        individually_eligible |= is_student
        # An adult outside the family needs no activity. wa_wccc_eligible asks
        # a parent whom such an adult claims.
        outside = outside_family(person, period)
        tested = is_head_or_spouse & ~outside
        return spm_unit.sum(tested & ~individually_eligible) == 0
