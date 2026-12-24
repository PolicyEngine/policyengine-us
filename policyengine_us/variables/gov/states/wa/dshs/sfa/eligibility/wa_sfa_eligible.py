from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    _wa_cash_income_eligible,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_student_earnings_exempt import (
    _is_unit_caretaker,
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
        # Pathway A: qualified alien in 5-year bar (WAC 388-400-0010(2)(a)).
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
        # to qualifying 19-20 year old SFA students per WAC 388-404-0005(3)
        # (full-time participation or qualifying disability education) and
        # DSHS EA-Z Manual (Income - Special Types, item 4).
        tanf_income_eligible = spm_unit("wa_tanf_income_eligible", period)
        if has_input_for_period(
            spm_unit.simulation, "wa_tanf_income_eligible", period
        ) or reform_changed_variable(
            spm_unit.simulation.tax_benefit_system, "wa_tanf_income_eligible", period
        ):
            income_eligible = tanf_income_eligible
        else:
            person = spm_unit.members
            year = period.this_year
            sfa_qualifying_student = person(
                "wa_sfa_student_pathway_eligible", period
            ) & (person("is_full_time_student", year) | person("is_disabled", year))
            sfa_student_exempt = person("wa_tanf_student_earnings_exempt", period) | (
                sfa_qualifying_student & ~_is_unit_caretaker(person, period)
            )
            income_eligible = _wa_cash_income_eligible(
                spm_unit, period, parameters, sfa_student_exempt
            )
        resources_eligible = spm_unit("wa_tanf_resources_eligible", period.this_year)
        return (
            demographic_eligible
            & (immigration_pathway | student_pathway | show_all)
            & income_eligible
            & resources_eligible
        )
