from policyengine_us.model_api import *


class wa_sfa_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington State Family Assistance eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        # WAC 388-400-0010(1)-(2): umbrella SFA eligibility subsections.
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0010",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0015",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0162",
    )

    def formula(spm_unit, period, parameters):
        # A combination unit can include both SFA and TANF recipients.
        sfa_status = spm_unit.members("wa_sfa_immigration_status_eligible", period)
        immigration_pathway = spm_unit.any(sfa_status)

        # Pathway B: 19-20 year old student, per WAC 388-400-0010(2)(c) and
        # the caretaker relative of such a student per (2)(d). Caretakers
        # are covered automatically because the student's presence in the
        # SPM unit makes the whole unit demographically eligible.
        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        tanf_status = spm_unit.members("wa_tanf_immigration_status_eligible", period)
        residency = spm_unit.members("wa_sfa_meets_residency_requirements", period)
        student = spm_unit.members("wa_sfa_student_pathway_eligible", period)
        has_19_20_student = spm_unit.any(
            student
            & residency
            & (sfa_status | tanf_status | spm_unit.project(show_all))
        )
        tanf_eligible = spm_unit("wa_tanf_eligible", period)
        student_pathway = has_19_20_student & ~tanf_eligible

        federal_demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        demographic_eligible = federal_demographic_eligible | has_19_20_student

        income_eligible = spm_unit("wa_tanf_income_eligible", period)
        countable_income = spm_unit("wa_tanf_countable_income", period)
        payment_standard = spm_unit("wa_sfa_payment_standard", period)
        resources_eligible = spm_unit("wa_tanf_resources_eligible", period.this_year)
        return (
            demographic_eligible
            & (immigration_pathway | student_pathway | show_all)
            & income_eligible
            & (countable_income < payment_standard)
            & resources_eligible
        )
