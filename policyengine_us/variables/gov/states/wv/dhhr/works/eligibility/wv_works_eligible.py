from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wv.dhhr.works.income.earned.wv_works_in_secondary_school import (
    in_secondary_school,
)


class wv_works_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for West Virginia WV Works"
    definition_period = MONTH
    reference = (
        "https://code.wvlegislature.gov/9-9-3/",
        "https://code.wvlegislature.gov/9-9-6/",
        # PDF pages 6, 13
        "https://bfa.wv.gov/media/39875/download?inline#page=6",
        # PDF pages 334-337, 587
        "https://bfa.wv.gov/media/40020/download?inline#page=334",
    )
    defined_for = StateCode.WV

    def formula(spm_unit, period, parameters):
        year = period.this_year
        p = parameters(period)
        works = p.gov.states.wv.dhhr.works
        gross_income_eligible = spm_unit("wv_works_income_eligible", period)
        size = spm_unit("wv_works_assistance_group_size", period)
        capped_size = np.clip(size, 1, works.max_household_size)
        payment_standard = works.payment_standard.amount[capped_size]
        countable_income = spm_unit("wv_works_countable_income", period)
        # W. Va. Code 9-9-6(d) allows cash assistance only when income is "below"
        # the test levels, so net income equal to the payment standard fails.
        net_income_eligible = np.round(countable_income, 2) < payment_standard

        tanf_child_ages = p.gov.hhs.tanf.cash.eligibility.age_limit
        person = spm_unit.members
        age = person("age_in_month", period)
        full_time_secondary = in_secondary_school(person, period) & person(
            "is_full_time_student", year
        )
        age_limit = where(
            full_time_secondary, tanf_child_ages.student, tanf_child_ages.non_student
        )
        has_relative = person("wv_works_has_specified_relative", period)
        emancipated = person("wv_works_is_emancipated", period)
        has_dependent_child = spm_unit.any(
            (age < age_limit) & has_relative & ~emancipated
        )

        resources_eligible = spm_unit("wv_works_resources_eligible", period)
        # Immigration eligibility per WV IMM Chapter 18
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        return (
            gross_income_eligible
            & (size > 0)
            & net_income_eligible
            & has_dependent_child
            & resources_eligible
            & immigration_eligible
        )
