from policyengine_us.model_api import *


class mn_mfip_has_rent_subsidy(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Minnesota family has or may have a federal rent subsidy"
    documentation = (
        "An entered voucher, public housing or amount of housing assistance, or a "
        "renter to whom the model itself may give housing assistance: one with rent "
        "in an area with a payment standard and an income limit. The family's "
        "income isn't looked at, because housing assistance counts the tanf amount, "
        "which depends on this. If such a renter has no subsidy, enter "
        "takes_up_housing_assistance_if_eligible as false. The model takes a "
        "subsidy as paid by the federal housing department. MFIP doesn't count one "
        "that isn't: enter mn_mfip_reported_rent_subsidy_exemption as EXEMPT for it."
    )
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6",
        "https://www.revisor.mn.gov/statutes/cite/142G.32#stat.142G.32.1",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        entered = spm_unit("receives_housing_assistance", period) | spm_unit.household(
            "is_in_public_housing", period
        )
        # Housing assistance counts tanf, so only an entered amount can be read.
        if has_input_for_period(spm_unit.simulation, "housing_assistance", period):
            entered = entered | (spm_unit("housing_assistance", period) > 0)
        tenure = spm_unit("spm_unit_tenure_type", period)
        rents = (
            (tenure == tenure.possible_values.RENTER)
            & spm_unit("takes_up_housing_assistance_if_eligible", period)
            & (spm_unit("hud_gross_rent", period) > 0)
        )
        has_income_limit = (spm_unit("hud_low_income_limit", period) > 0) | (
            spm_unit.household("ami", period) > 0
        )
        has_payment_standard = spm_unit.household("pha_payment_standard", period) > 0
        return entered | (rents & has_income_limit & has_payment_standard)
