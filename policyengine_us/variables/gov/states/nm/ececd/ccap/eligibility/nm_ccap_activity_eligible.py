from policyengine_us.model_api import *


class nm_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for New Mexico CCAP based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.015.0002.html",
        "https://www.srca.nm.gov/parts/title08/08.009.0003.html",
        "https://www.nmececd.org/wp-content/uploads/2025/11/8.9.3_integrated_FULL-TEXT.pdf#page=11",
        "https://www.nmlegis.gov/Sessions/26%20Regular/final/SB0241.pdf#page=8",
        "https://www.srca.nm.gov/wp-content/uploads/2025/06/8.102.410amend.html",
        # PDF pages 3, 5, 10-11
        "https://prod-rf-lambda.rtssaas.com/PublicFiles/d89c47bd0d70402dba89b03a22bda6d1/b0e207a9-a1a3-412d-9660-0a6e925f6f25/8.9.3.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        # 8.15.2.11.I / 8.15.2.7 (8.9.3.11.H / 8.9.3.7 from 2022-11-01):
        # benefits are for families working, attending school, or in a
        # job-training/educational program. The rule requires the activity to
        # be present (it does not set a minimum-hours floor), so we test for
        # any work hours or full-time student status. Each head/spouse
        # caretaker must independently meet the activity requirement.
        p = parameters(period).gov.states.nm.ececd.ccap.eligibility
        person = spm_unit.members
        year = period.this_year
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        hours_worked = person("weekly_hours_worked", year)
        is_student = person("is_full_time_student", year)
        # SB 241 §4(C)(5) and 8.9.3.10(H) NMAC: each resident caretaker must
        # independently qualify; family TANF enrollment only satisfies the
        # activity test for caretakers personally eligible for TANF (excluding
        # immigration-ineligible caretakers per 8.102.410.10(H)(3) and (L) NMAC
        # and ongoing SSI recipients per 8.102.410.12(C)(1) NMAC).
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        caretaker_tanf_eligible = (
            p.tanf_receipt_qualifies
            & spm_unit.project(spm_unit("is_tanf_enrolled", period))
            & person("is_citizen_or_legal_immigrant", year)
            & ~receives_ssi
        )
        individually_eligible = (
            (hours_worked > 0) | is_student | caretaker_tanf_eligible
        )
        has_caretaker = spm_unit.sum(is_head_or_spouse) > 0
        no_ineligible_caretaker = (
            spm_unit.sum(is_head_or_spouse & ~individually_eligible) == 0
        )
        # Covers other approved activities and statuses, including job training.
        meets_ccdf = spm_unit("meets_ccdf_activity_test", year)
        return (has_caretaker & no_ineligible_caretaker) | meets_ccdf
