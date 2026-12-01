from policyengine_us.model_api import *


class az_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Arizona TANF"
    definition_period = MONTH
    reference = (
        "https://www.azleg.gov/ars/46/00292.htm",
        "https://www.azleg.gov/ars/46/00101.htm",
        "https://dbmefaapolicy.azdes.gov/FAA3/CA_Dependent_Child.html",
        "https://dbmefaapolicy.azdes.gov/FAA3/LPR_Additional_Requirements.html",
    )
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        # Use federal demographic eligibility (minor child or pregnant)
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        # Must be US citizen or qualified alien
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        income_eligible = spm_unit("az_tanf_income_eligible", period)
        resources_eligible = spm_unit("az_tanf_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )

    def formula_1997_08_01(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        age = person("age", year)
        is_student = person("is_in_secondary_school", year)
        p = parameters(period).gov
        age_limit = p.states.az.hhs.tanf.eligibility.age_limit
        dependent_child = age < where(
            is_student, age_limit.student, age_limit.non_student
        )

        status = person("immigration_status", year)
        is_citizen = status == status.possible_values.CITIZEN
        tanf = p.hhs.tanf
        is_bar_exempt = np.isin(
            status.decode_to_str(), tanf.bar_exempt_immigration_statuses
        )
        is_qualified = person("is_citizen_or_legal_immigrant", year)
        past_bar = person("years_since_us_entry", year) >= tanf.five_year_bar_years
        immigration_eligible = is_citizen | is_bar_exempt | (is_qualified & past_bar)

        return (
            spm_unit.any(dependent_child)
            & spm_unit.any(immigration_eligible)
            & spm_unit("az_tanf_income_eligible", period)
            & spm_unit("az_tanf_resources_eligible", period)
        )
