from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    _wa_cash_income_eligible,
)


class wa_sfa_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington State Family Assistance eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0010",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-424-0015",
        "https://www.dshs.wa.gov/income-special-types",
    )

    def formula(spm_unit, period, parameters):
        # Pathway A: qualified alien in the 5-year bar or a resident with a listed
        # nonqualified status (WAC 388-400-0010(2)(a)-(b)).
        has_sfa_eligible_immigrant = (
            add(spm_unit, period, ["wa_sfa_immigration_status_eligible"]) > 0
        )
        has_tanf_eligible_immigrant = (
            add(spm_unit, period, ["wa_tanf_immigration_status_eligible"]) > 0
        )
        immigration_pathway = has_sfa_eligible_immigrant & ~has_tanf_eligible_immigrant

        # Pathway B: 19-20 year old student, per WAC 388-400-0010(2)(c) and
        # the caretaker relative of such a student per (2)(d). Caretakers
        # are covered automatically because the student's presence in the
        # SPM unit makes the whole unit demographically eligible.
        has_19_20_student = (
            add(spm_unit, period, ["wa_sfa_student_pathway_eligible"]) > 0
        )
        tanf_eligible = spm_unit("wa_tanf_eligible", period)
        student_pathway = has_19_20_student & ~tanf_eligible

        federal_demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        demographic_eligible = federal_demographic_eligible | has_19_20_student

        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        # Read wa_tanf_income_eligible unconditionally so overrides/reforms on
        # it propagate to SFA, while extending the student earnings disregard
        # to 19-20 year old SFA students.
        tanf_income_eligible = spm_unit("wa_tanf_income_eligible", period)
        if has_input_for_period(
            spm_unit.simulation, "wa_tanf_income_eligible", period
        ) or reform_changed_variable(
            spm_unit.simulation.tax_benefit_system, "wa_tanf_income_eligible", period
        ):
            income_eligible = tanf_income_eligible
        else:
            income_eligible = _wa_cash_income_eligible(
                spm_unit,
                period,
                parameters,
                spm_unit.members("wa_sfa_student_earnings_exempt", period),
                spm_unit("wa_sfa_countable_income", period),
            )
        resources_eligible = spm_unit("wa_tanf_resources_eligible", period.this_year)
        return (
            demographic_eligible
            & (immigration_pathway | student_pathway | show_all)
            & income_eligible
            & resources_eligible
        )
