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
        dependent_child = person("az_tanf_dependent_child", period)
        immigration_eligible = person("az_tanf_immigration_eligible", period)
        applicants = person("az_tanf_child_only_applicant", period) | person(
            "az_tanf_kinship_foster_child", period
        )
        # In a child-only application an unmarked sibling cannot qualify
        # the unit on behalf of an ineligible applicant.
        qualifying = dependent_child & immigration_eligible
        has_child = where(
            spm_unit.any(applicants),
            spm_unit.any(person("az_tanf_child_only_payment_member", period)),
            spm_unit.any(qualifying),
        )
        return (
            has_child
            & spm_unit("az_tanf_income_eligible", period)
            & spm_unit("az_tanf_resources_eligible", period)
        )
