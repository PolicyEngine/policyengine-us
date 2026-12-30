from policyengine_us.model_api import *


class is_medicaid_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Medicaid"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396a/#a-10",
        "https://www.kff.org/racial-equity-and-health-policy/fact-sheet/key-facts-on-health-coverage-of-immigrants",
        "https://webserver.rilegislature.gov/Statutes/TITLE42/42-12.3/42-12.3-3.htm",
        "https://www.nysenate.gov/legislation/laws/SOS/366",
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        categorically_eligible = category != category.possible_values.NONE
        immigration_status_eligible = person(
            "is_medicaid_immigration_status_eligible", period
        )
        # 130 CMR 505.004(D)-(E) accepts a state finding of nonqualified
        # PRUCOL for this route only. It does not establish federal match.
        immigration_status_eligible = immigration_status_eligible | (
            (category == category.possible_values.MA_COMMONHEALTH_CHILD)
            & person("ma_commonhealth_child_nonqualified_prucol", period)
        )
        ca_ffyp_eligible = person("ca_ffyp_eligible", period)
        il_hbi_eligible = person("il_hbi_eligible", period)
        ri_postpartum_eligible = person(
            "ri_medicaid_state_funded_postpartum_eligible", period
        )

        work_requirement_in_effect = person(
            "is_medicaid_work_requirement_in_effect", period
        )
        federal_work_requirement_eligible = True
        federal_medicaid_eligible = categorically_eligible & immigration_status_eligible
        if work_requirement_in_effect.any():
            work_requirement_eligible = person(
                "medicaid_work_requirement_eligible", period
            )
            work_requirement_applicable = person(
                "is_medicaid_work_requirement_applicable_adult", period
            )
            federal_work_requirement_eligible = (
                ~work_requirement_in_effect
                | ~work_requirement_applicable
                | work_requirement_eligible
            )

        ar_p = parameters(period).gov.states.ar.dhs.medicaid.work_requirements
        ar_work_requirement_eligible = True
        if ar_p.applies:
            state = person.household("state_code_str", period)
            ar_work_requirement_eligible = where(
                state == "AR",
                person("ar_medicaid_work_requirement_eligible", period),
                True,
            )
        return (
            (
                federal_medicaid_eligible
                & (
                    (federal_work_requirement_eligible & ar_work_requirement_eligible)
                    | (person("medicaid_transitional_coverage_fraction", period) >= 1)
                )
            )
            | ca_ffyp_eligible
            | il_hbi_eligible
            | person("ny_non_magi_daca_medicaid_eligible", period)
            | ri_postpartum_eligible
        )
