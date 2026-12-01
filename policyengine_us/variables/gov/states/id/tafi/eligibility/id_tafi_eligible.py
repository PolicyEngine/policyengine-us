from policyengine_us.model_api import *


def _meets_other_requirements(spm_unit, period):
    # Immigration eligibility uses the federal baseline (archived IDAPA 16.03.08.131).
    immigration_eligible = (
        add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
    )
    resources_eligible = spm_unit("id_tafi_resources_eligible", period)
    income_eligible = spm_unit("id_tafi_grant_standard", period) > 0
    return immigration_eligible & resources_eligible & income_eligible


class id_tafi_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Idaho TAFI eligible"
    definition_period = MONTH
    reference = (
        # PDF pages 6, 10-11, 14, 21
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=6",
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )
    defined_for = StateCode.ID

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        return demographic_eligible & _meets_other_requirements(spm_unit, period)

    def formula_2022_03_17(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi.eligibility
        age = spm_unit.members("age", period.this_year)
        is_pregnant = spm_unit.members("is_pregnant", period.this_year)
        pregnancy_month = spm_unit.members("current_pregnancy_month", period)

        is_child = age < p.dependent_child_age_limit
        # Idaho requires the applicant to be unable to work for medical reasons.
        # The model has no input for this condition.
        is_third_trimester = is_pregnant & (
            pregnancy_month >= p.third_trimester_start_month
        )
        demographic_eligible = spm_unit.any(is_child | is_third_trimester)
        return demographic_eligible & _meets_other_requirements(spm_unit, period)
