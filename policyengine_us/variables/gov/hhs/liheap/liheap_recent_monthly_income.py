from policyengine_us.model_api import *


class liheap_recent_monthly_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    default_value = -1
    label = "Monthly countable household income for the LIHEAP application"
    documentation = (
        "Enter the monthly equivalent of recent income after state exclusions "
        "and disregards for Arkansas, Georgia or Louisiana. Zero means no "
        "countable income. One amount counts for the heating and the cooling "
        "award of the year, so enter it only if it holds for every application "
        "in that year. Otherwise leave it blank to estimate from annual income. "
        "In Louisiana, annual bills stand in for the current energy cost unless "
        "la_liheap_current_monthly_energy_cost is entered too."
    )
    reference = (
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=56",
        "https://liheapch.acf.gov/docs/2025/manuals/GA_Manual_2025.pdf#page=91",
        "https://www.lhc.la.gov/hubfs/Document%20Libraries/Energy%20Assistance/Louisiana%20LIHEAP%20Service%20Delivery%20Guide%20-%20FINAL%20-%20Effective%20April%201%2c%202026.pdf#page=36",
    )
