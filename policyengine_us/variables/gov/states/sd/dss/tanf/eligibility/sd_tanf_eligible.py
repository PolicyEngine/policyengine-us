from policyengine_us.model_api import *


class sd_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for South Dakota TANF"
    definition_period = MONTH
    documentation = (
        "South Dakota requires a dependent child in the month. At age 18, "
        "sd_tanf_secondary_attendance determines full-time secondary enrollment. "
        "If unknown, FULL_TIME_SECONDARY in sd_tanf_school_attendance qualifies "
        "the pupil for that month if sd_tanf_meets_child_dependency_conditions "
        "is true for it. With a child under 18 in the unit, this needs "
        "that child's parent IDs: one of a parent in the unit, or both. "
        "Alternatively, enter is_in_secondary_school. "
        "The model assumes full-time "
        "attendance unless is_full_time_student is false. One entry of "
        "is_full_time_student sets everybody without an entry to false, so enter "
        "it for each person. For children under 18, and for the annual and "
        "general school entries, the model does not test for lack of parental "
        "support or parental unemployment here."
    )
    reference = (
        "https://sdlegislature.gov/api/Statutes/28-7A-2.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html",
        # PDF pages 4-5
        "https://dss.sd.gov/docs/economicassistance/tanf/TANFStatePlan.pdf#page=4",
    )
    defined_for = StateCode.SD

    def formula_1997_09_01(spm_unit, period, parameters):
        year = period.this_year
        has_dependent_child = spm_unit.any(
            spm_unit.members("sd_tanf_dependent_child", period)
        )
        immigration_eligible = (
            add(spm_unit, year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        income_eligible = spm_unit("sd_tanf_income_eligible", period)
        resources_eligible = spm_unit("sd_tanf_resources_eligible", period)
        return (
            has_dependent_child
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
