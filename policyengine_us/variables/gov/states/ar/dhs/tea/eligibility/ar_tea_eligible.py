from policyengine_us.model_api import *


class ar_tea_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arkansas TEA eligible"
    definition_period = MONTH
    reference = (
        # 20 CAR § 502-403, PDF pages 61-62
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=61",
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=43",
    )
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        return demographic_eligible & _meets_other_requirements(spm_unit, period)

    def formula_1997_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.eligibility
        age = spm_unit.members("age", period.this_year)
        is_pregnant = spm_unit.members("is_pregnant", period)
        demographic_eligible = spm_unit.any((age < p.child_age_limit) | is_pregnant)
        return demographic_eligible & _meets_other_requirements(spm_unit, period)


def _meets_other_requirements(spm_unit, period):
    income_eligible = spm_unit("ar_tea_income_eligible", period)
    resources_eligible = spm_unit("ar_tea_resources_eligible", period)
    # Must have at least one U.S. citizen or qualified immigrant.
    immigration_eligible = (
        add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
    )
    return income_eligible & resources_eligible & immigration_eligible
