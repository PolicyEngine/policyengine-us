from policyengine_us.model_api import *


class ma_commonhealth_child_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.MA
    label = "Eligible for MassHealth CommonHealth as a child"
    documentation = (
        "130 CMR 505.004(D)-(H). A disability or blindness determination "
        "and ineligibility for MassHealth Standard are required. Report the "
        "state determination directly for special Standard categories or "
        "noncompliance with required insurance enrollment."
    )
    reference = (
        # PDF pages 3, 11-13
        "https://www.mass.gov/doc/130-cmr-505000-masshealth-coverage-types-5/download#page=3",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov
        child = p.states.ma.hhs.medicaid.commonhealth.child
        age = person("age", period)
        under_limit = (
            age < p.hhs.medicaid.eligibility.categories.worker_buy_in.MA.min_age
        )
        disability = (
            person("is_blind", period)
            | person("is_ssi_disabled", period)
            | (
                (age >= child.sga_exception_age)
                & person("meets_ssi_disability_criteria", period)
            )
        )
        if not (under_limit & disability).any():
            return False
        prucol = person("ma_commonhealth_child_nonqualified_prucol", period)
        standard = any_(
            person,
            period,
            [
                "is_infant_for_medicaid",
                "is_young_child_for_medicaid",
                "is_older_child_for_medicaid",
                "is_ssi_recipient_for_medicaid",
                "is_optional_senior_or_disabled_for_medicaid",
                "is_pregnant_for_medicaid",
                "is_parent_for_medicaid",
            ],
        )
        status = person("is_medicaid_immigration_status_eligible", period)
        return under_limit & disability & (prucol | (status & ~standard))
