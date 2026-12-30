from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.va_medicaid_medically_needy_youth_status import (
    va_youth_budget,
)


class is_in_medicaid_medically_needy_category(Variable):
    value_type = bool
    entity = Person
    label = "In Medicaid medically needy category"
    documentation = "Whether this person is in a Medicaid category for which there is a medically needy pathway."
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.301#p-435.301(b)",
        "https://www.ecfr.gov/current/title-42/section-435.308",
        "https://www.ecfr.gov/current/title-42/section-435.310",
        "https://www.ecfr.gov/current/title-42/section-435.4",
        "https://www.ecfr.gov/current/title-42/section-435.322",
        "https://www.ecfr.gov/current/title-42/section-435.324",
        "https://uscode.house.gov/us/usc/t42/s1396a/",
        "https://www.kff.org/report-section/medicaid-financial-eligibility-for-seniors-and-people-with-disabilities-findings-from-a-50-state-survey-appendix-tables/",
    )

    def formula(person, period, parameters):
        mn = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
        aged_threshold = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        state = person.household("state_code_str", period)
        age = person("age", period)
        # 42 CFR 435.301(b)(1)(ii) requires coverage of children under 18;
        # 42 CFR 435.308 lets a state cover every child up to 19, 20 or 21.
        # Some states separately cover students above the general limit.
        is_child = (age < mn.child.age_limit[state]) | person(
            "is_medicaid_medically_needy_student", period.first_month
        )
        va = state == "VA"
        if va.any():
            va_policy = parameters(
                period
            ).gov.hhs.medicaid.eligibility.categories.medically_needy.family.VA
            for month in period.get_subperiods(MONTH):
                youth, _ = va_youth_budget(person, month, parameters)
                is_child = is_child | (va & youth)
                if va_policy.child_continuous_months:
                    is_child = is_child | (
                        va
                        & (
                            person("monthly_age", month)
                            < va_policy.child_continuous_age_limit
                        )
                        & person(
                            "va_medicaid_medically_needy_child_continuation", month
                        )
                        & ~person(
                            "va_medicaid_medically_needy_child_protection_ended", month
                        )
                    )
        # The disabled flag follows KFF's "people with disabilities", which
        # includes blind people; federal rules list blind (42 CFR 435.322)
        # and disabled (42 CFR 435.324) as parallel medically needy groups.
        is_blind_or_disabled = any_(person, period, ["is_blind", "is_ssi_disabled"])
        is_senior = age >= aged_threshold
        # 42 CFR 435.301(b)(1)(iii) continues coverage through the postpartum
        # period for a woman who was receiving Medicaid as medically needy on
        # the day her pregnancy ended, and 42 U.S.C. 1396a(e)(16) lets a
        # state run that period to 12 months. No input records the earlier
        # coverage, so the model assumes it, as the pregnancy group does: a
        # woman inside her state's postpartum period is in the group. Her
        # coverage continues whatever changes after the pregnancy ends, but
        # the financial tests here read her current circumstances.
        is_pregnant = person("is_pregnant_for_medicaid_nfc", period)
        is_parent = person("is_medically_needy_caretaker_for_medicaid", period)
        categories = [mn.child.child, mn.disabled, mn.parent, mn.pregnant, mn.senior]
        category_covered = [parameter[state] > 0 for parameter in categories]
        in_category = [
            is_child,
            is_blind_or_disabled,
            is_parent,
            is_pregnant,
            is_senior,
        ]
        return np.logical_or.reduce(
            [
                person_in_category & category_is_covered
                for person_in_category, category_is_covered in zip(
                    in_category, category_covered
                )
            ]
        )
