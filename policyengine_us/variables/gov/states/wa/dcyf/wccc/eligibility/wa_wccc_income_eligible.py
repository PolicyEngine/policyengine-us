from policyengine_us.model_api import *


class wa_wccc_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income eligible for Washington WCCC"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.802",
        "https://lawfilesext.leg.wa.gov/law/wsr/2026/20/26-20-064.htm",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0023",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0075",
        "https://lawfilesext.leg.wa.gov/law/wsr/2022/05/22-05-007.htm",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.814",
    )

    def formula(spm_unit, period, parameters):
        # Retain the earlier model outside the Fair Start period.
        return spm_unit("wa_wccc_countable_income", period) <= spm_unit(
            "wa_wccc_smi_limit", period
        )

    def formula_2021_10_01(spm_unit, period, parameters):
        return meets_income_limit(spm_unit, period, parameters)

    def formula_2024_11_01(spm_unit, period, parameters):
        # RCW 43.216.802(3) covers eligibility as well as receipt.
        # Use existing determinations. Computing SNAP here would deduct
        # childcare expenses net of the very WCCC payment being determined.
        supplied = spm_unit.simulation._get_recorded_input_array
        categorical = spm_unit("receives_snap", period) | spm_unit(
            "wa_wccc_state_food_assistance", period
        )
        eligible = supplied("is_snap_eligible", period)
        allotment = supplied("snap", period)
        if eligible is not None:
            categorical = categorical | eligible
        if allotment is not None:
            categorical = categorical | (allotment > 0)
        return categorical | meets_income_limit(spm_unit, period, parameters)


def meets_income_limit(spm_unit, period, parameters):
    comparison = spm_unit("wa_wccc_income_limit_comparison", period)
    p = parameters(period).gov.states.wa.dcyf.wccc.eligibility.income
    is_homeless = spm_unit("wa_wccc_hgp_eligible", period)
    uses_homeless_rate = p.homeless_smi_limit_applies & is_homeless
    has_high_school_parent = spm_unit.any(
        spm_unit.members("wa_wccc_high_school_parent", period)
    )

    # WAC 110-15-0023(2)(b) sets a strict homeless grace period limit.
    # RCW 43.216.814(3)(a)(ii) sets an inclusive high-school parent limit.
    return where(
        uses_homeless_rate & ~has_high_school_parent,
        comparison < 0,
        comparison <= 0,
    )
