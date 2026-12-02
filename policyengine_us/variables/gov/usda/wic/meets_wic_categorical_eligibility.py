from policyengine_us.model_api import *


class meets_wic_categorical_eligibility(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    documentation = "Meets the program participation eligibility criteria for WIC"
    label = "Meets WIC categorical (program participation) eligibility"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-246.7#p-246.7(d)(2)(vi)(A)"
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        # 7 CFR 246.7(d)(2)(vi)(A) recognizes documented TANF eligibility.
        meets_snap_or_tanf_route = (
            (add(spm_unit, period, ["snap", "tanf"]) > 0)
            | spm_unit("receives_snap", period)
            | spm_unit("receives_tanf", period)
            | spm_unit("nd_tanf_certified_eligible", period)
        )
        receives_medicaid = person("medicaid_enrolled", period)
        # "is a member of a family in which a pregnant woman or an infant receives [Medicaid]."
        pregnant = person("is_pregnant", period)
        wic_category = person("wic_category", period)
        infant = wic_category == wic_category.possible_values.INFANT
        pregnant_or_infant_medicaid_in_spmu = spm_unit.any(
            receives_medicaid & (pregnant | infant)
        )
        return (
            meets_snap_or_tanf_route
            | receives_medicaid
            | pregnant_or_infant_medicaid_in_spmu
        )
