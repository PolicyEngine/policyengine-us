from policyengine_us.model_api import *


class household_net_income_including_health_benefits(Variable):
    value_type = float
    entity = Household
    label = "Net income including health benefits"
    definition_period = YEAR
    unit = USD

    def formula(household, period, parameters):
        net = household("household_net_income", period)
        health = household("healthcare_benefit_value", period)
        # The refundable credit is already in household net income.
        overlap = add(household, period, ["premium_tax_credit_in_force"])
        p = parameters(period).gov
        if (
            p.simulation.include_health_benefits_in_net_income
            and "household_health_benefits" in p.household.household_benefits
        ):
            # Only components of healthcare_benefit_value can overlap.
            # The assigned ACA credit is separate from the credit in force.
            health_components = (
                "medicaid_cost",
                "msp_cost",
                "part_d_lis",
                "chip",
                "assigned_aca_ptc",
                "assigned_ca_premium_subsidy",
                "basic_health_program",
                "assigned_co_omnisalud",
                # A reform's own list may still name the aid before take-up.
                "co_omnisalud",
                "assigned_co_premium_assistance",
                "assigned_ct_covered_connecticut",
                "assigned_ct_temporary_premium_assistance",
                "assigned_ma_connector_care",
                "assigned_md_premium_assistance",
                "assigned_nj_njhps",
                "assigned_nm_premium_assistance",
                "assigned_nm_puente_health_premium_assistance",
                "or_healthier_oregon_cost_outside_medicaid",
                "assigned_ri_rimap",
                "assigned_vt_premium_assistance",
                "assigned_wa_cascade_care_savings",
            )
            configured = p.household.household_health_benefits
            shared = [name for name in health_components if name in configured]
            if shared:
                # A blank subtotal becomes zero when another home supplies one.
                # Only the amount included in this home's net income overlaps.
                overlap = overlap + min_(
                    add(household, period, shared),
                    household("household_health_benefits", period),
                )
        return net + health - overlap
