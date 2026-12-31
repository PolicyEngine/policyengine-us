from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.wa.dshs.rca.wa_rca import (
    get_wa_rca_deduction_for_others,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    _wa_cash_income_eligible,
)


class wa_rca_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington Refugee Cash Assistance eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0030",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-466-0120",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-E/section-400.53",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-J/section-400.211",
    )
    # Applying WAC 388-400-0030(2)(b) requires TANF sanction history.
    #
    # NOTE on years_since_us_entry semantics: per 45 CFR 400.211(b), for
    # asylees and Cuban-Haitian entrants the ORR clock runs from the date
    # the qualifying status was granted, not from physical US entry. The
    # variable's own label ("Years since US entry or qualified immigration
    # status grant") acknowledges this — callers building inputs for those
    # populations should encode years-since-status-grant rather than
    # years-since-physical-entry.

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        window_eligible = person("wa_rca_immigration_window_eligible", period)
        excluded = person("wa_rca_excluded_person", period)
        has_rca_eligible_member = spm_unit.any(
            (window_eligible | spm_unit.project(show_all)) & ~excluded
        )

        tanf_eligible = spm_unit("wa_tanf_eligible", period)
        sfa_eligible = spm_unit("wa_sfa_eligible", period)
        not_otherwise_eligible = ~tanf_eligible & ~sfa_eligible

        income_eligible = spm_unit("wa_tanf_income_eligible", period)
        # TANF's test takes off the difference between the payment standards. Until
        # July 2024 more came off for a spouse who didn't apply. An entered or
        # reformed wa_tanf_income_eligible stands.
        deduction, difference = get_wa_rca_deduction_for_others(
            spm_unit, period, parameters
        )
        more = deduction - difference
        if np.any(more) and not (
            has_input_for_period(spm_unit.simulation, "wa_tanf_income_eligible", period)
            or reform_changed_variable(
                spm_unit.simulation.tax_benefit_system,
                "wa_tanf_income_eligible",
                period,
            )
        ):
            income_eligible = _wa_cash_income_eligible(
                spm_unit,
                period,
                parameters,
                person("wa_tanf_student_earnings_exempt", period),
                spm_unit("wa_tanf_countable_income", period) - more,
            )
        resources_eligible = spm_unit("wa_tanf_resources_eligible", period)

        return (
            has_rca_eligible_member
            & (not_otherwise_eligible | show_all)
            & income_eligible
            & resources_eligible
        )
