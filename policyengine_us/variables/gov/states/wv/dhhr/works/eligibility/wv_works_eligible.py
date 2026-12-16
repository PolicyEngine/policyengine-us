from policyengine_us.model_api import *


class wv_works_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for West Virginia WV Works"
    definition_period = MONTH
    reference = (
        "https://code.wvlegislature.gov/9-9/",
        "https://bfa.wv.gov/media/40020/download?inline#page=587",
    )
    defined_for = StateCode.WV

    def formula(spm_unit, period, parameters):
        income_eligible = spm_unit("wv_works_income_eligible", period)
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        resources_eligible = spm_unit("wv_works_resources_eligible", period)
        # Immigration eligibility per WV IMM Chapter 18
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        eligible = (
            income_eligible
            & demographic_eligible
            & resources_eligible
            & immigration_eligible
        )

        p = parameters(period).gov.states.wv.dhhr.works
        size = spm_unit("spm_unit_size", period.this_year)
        capped_size = min_(size, p.max_household_size)
        payment_standard = p.payment_standard.amount[capped_size]
        countable_income = spm_unit("wv_works_countable_income", period)
        return eligible & (countable_income <= payment_standard)
