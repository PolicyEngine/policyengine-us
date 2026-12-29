from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_payment_withheld import (
    family_receives_tanf,
)
from policyengine_us.variables.gov.states.ny.hhs.medicaid.ny_non_magi_daca_medicaid_eligible import (
    medicaid_enrollment_for_wic_and_lifeline,
)
from policyengine_us.variables.gov.usda.wic.wic_category import wic_pregnancy_month


class meets_wic_categorical_eligibility(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    documentation = "Meets the program participation eligibility criteria for WIC"
    label = "Meets WIC categorical (program participation) eligibility"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1786#d_2_A",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title7-vol4/pdf/CFR-2025-title7-vol4-sec246-7.pdf#page=6",
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        state = person.household("state_code", period.this_year)
        # https://www.law.cornell.edu/uscode/text/42/1786#d_2_A_ii
        meets_snap_or_tanf_route = (
            (spm_unit("snap", period) > 0)
            | family_receives_tanf(spm_unit, period)
            | spm_unit("receives_snap", period)
            | spm_unit("receives_tanf", period)
            | ((state == StateCode.ND) & spm_unit("nd_tanf_certified_eligible", period))
        )
        receives_medicaid = medicaid_enrollment_for_wic_and_lifeline(person, period)
        # "is a member of a family in which a pregnant woman or an infant receives [Medicaid]."
        pregnant = person("is_pregnant", period.this_year) | wic_pregnancy_month(
            person, period
        )
        wic_category = person("wic_category", period)
        infant = wic_category == wic_category.possible_values.INFANT
        foster_child = person("ga_wic_foster_child", period)
        pregnant_or_infant_medicaid_in_spmu = spm_unit.any(
            receives_medicaid & (pregnant | infant) & ~foster_child
        )
        return (
            foster_child
            | meets_snap_or_tanf_route
            | ((state == StateCode.NE) & spm_unit("ne_adc_has_unissued_grant", period))
            | receives_medicaid
            | pregnant_or_infant_medicaid_in_spmu
        )
