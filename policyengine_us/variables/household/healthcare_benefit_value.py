from policyengine_us.model_api import *


class healthcare_benefit_value(Variable):
    value_type = float
    label = "Cash equivalent of health coverage"
    entity = Household
    definition_period = YEAR
    unit = USD
    documentation = (
        "Annual canonical household resource value of health coverage. This "
        "uses annual health-value and government-cost proxy variables directly, "
        "including assigned_aca_ptc for ACA premium tax credits. CHIP is counted "
        "through `chip`, which is gated on eligibility, take-up, and enrollment. "
        "The Medicare Part D low-income subsidy counts through `part_d_lis`; "
        "Medicare's own spending (`medicare_cost`) is not included. Healthier "
        "Oregon counts only for people whose coverage isn't in `medicaid_cost`."
    )
    adds = [
        "medicaid_cost",
        "msp_cost",
        "part_d_lis",
        "chip",
        "assigned_aca_ptc",
        "assigned_ca_premium_subsidy",
        "basic_health_program",
        "assigned_co_omnisalud",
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
    ]
