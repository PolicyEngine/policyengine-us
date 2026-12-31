from policyengine_us.model_api import *


class hud_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "HUD countable unearned income"
    unit = USD
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-24/section-5.609"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # Foster children and adults are not family members (24 CFR 5.603), so
        # their own income does not count.
        is_family_member = ~person("is_in_foster_care", period)
        unearned_income = spm_unit.sum(
            person("hud_unearned_income", period) * is_family_member
        )
        # SFA is unit income under 24 CFR 5.609(a)(1). In display months
        # Washington shows alternative grants alongside TANF, not extra aid.
        for month in period.get_subperiods(MONTH):
            # The payment standards start in 2015. Before that only an entered
            # grant counts.
            if month.start.year < 2015 and not has_input_for_period(
                spm_unit.simulation, "wa_sfa", month
            ):
                continue
            display = spm_unit("wa_show_all_cash_assistance_programs", month)
            unearned_income = unearned_income + where(
                display, 0, spm_unit("wa_sfa", month)
            )
        # These grants belong to the unit, so count each in full.
        return unearned_income + add(
            spm_unit, period, ["tanf", "ny_safety_net_assistance_for_benefits"]
        )
