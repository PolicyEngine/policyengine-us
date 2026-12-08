from policyengine_us.model_api import *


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
        # Classes a state covers to a higher age (foster care, subsidized
        # adoption, institutions, 18-year-old students) are not modeled.
        is_child = age < mn.child.age_limit[state]
        # The disabled flag follows KFF's "people with disabilities", which
        # includes blind people; federal rules list blind (42 CFR 435.322)
        # and disabled (42 CFR 435.324) as parallel medically needy groups.
        is_blind_or_disabled = any_(person, period, ["is_blind", "is_ssi_disabled"])
        is_senior = age >= aged_threshold
        # 42 CFR 435.301(b)(1)(iii) continues coverage after a pregnancy only
        # for a woman who was receiving Medicaid as medically needy on the day
        # the pregnancy ended. No input records that earlier coverage, so the
        # group counts a woman only while she is pregnant.
        is_pregnant = person("is_pregnant", period)
        # 42 CFR 435.310 covers parents and other caretaker relatives of a
        # dependent child. 42 CFR 435.4 defines a dependent child as one
        # deprived of parental support by the death, absence, incapacity or
        # unemployment of a parent, unless the state plan drops that
        # requirement; the medically needy group keeps its own election.
        is_caretaker = person("is_medicaid_caretaker_of_dependent_child", period)
        caretaker = mn.caretaker_relative
        deprivation = caretaker.deprivation
        # The tax unit's head and spouse stand in for the child's parents.
        # A parent reported as disabled or blind counts as incapacitated.
        is_incapacitated = any_(
            person, period, ["is_disabled", "is_blind", "is_ssi_disabled"]
        )
        counts_aged_parent = deprivation.aged_parent[state].astype(bool)
        counts_unemployed_parent = deprivation.unemployed_parent[state].astype(bool)
        works_under_hours_limit = (
            person("monthly_hours_worked", period) < deprivation.unemployed_parent_hours
        )
        parent_meets_ground = (
            is_incapacitated
            | (counts_aged_parent & is_senior)
            | (counts_unemployed_parent & works_under_hours_limit)
        )
        is_parent_figure = person("is_tax_unit_head_or_spouse", period)
        has_parent_meeting_ground = person.tax_unit.any(
            is_parent_figure & parent_meets_ground
        )
        # A single parent stands for a child whose other parent is absent
        # or deceased.
        is_deprived = (
            person("is_single_parent_household", period) | has_parent_meeting_ground
        )
        requires_deprivation = caretaker.requires_deprivation[state].astype(bool)
        is_parent = is_caretaker & (~requires_deprivation | is_deprived)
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
