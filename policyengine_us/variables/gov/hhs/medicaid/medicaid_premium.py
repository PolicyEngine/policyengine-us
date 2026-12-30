from policyengine_us.model_api import *


class medicaid_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Medicaid premium"
    unit = USD
    documentation = (
        "Annual household-paid Medicaid premium or premium-like contribution "
        "(e.g. Indiana HIP POWER Account, Michigan Healthy Michigan Plan "
        "contributions, Montana HELP premiums). Zero by default; state-level "
        "variables add their contributions. Michigan Healthy Michigan "
        "contributions were eliminated 2024-01-01 and Montana HELP premiums "
        "were eliminated 2023-01-01; Indiana HIP POWER Account contributions "
        "have been paused since 2020-03-01. Working disabled Buy-In premiums "
        "are routed through the Medicaid working disabled Buy-In premium "
        "variable; California 250% Working Disabled Program premiums are zero "
        "as of 2022-07-01. Schedules are still encoded for reform analysis."
    )
    definition_period = YEAR
    reference = "https://www.medicaid.gov/medicaid/section-1115-demonstrations/"
    adds = [
        "in_hip_power_account_contribution",
        "mi_healthy_michigan_contribution",
        "mt_help_premium",
        "medicaid_working_disabled_buy_in_premium",
        "ma_commonhealth_child_medicaid_premium",
        "medicaid_child_buy_in_annual_premium",
        "medicaid_child_home_care_annual_premium",
    ]
