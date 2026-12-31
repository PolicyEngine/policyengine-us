from policyengine_us.model_api import *


class ny_mbi_wpd_earned_income(Variable):
    value_type = float
    entity = Person
    label = "New York MBI-WPD wages and net self-employment earnings before disregards"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/04adm-5.pdf#page=9",
        "https://www.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=159",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/program/buy_in/docs/working_people_with_disabilities.pdf#page=6",
    )

    adds = [
        "ssi_earned_income",
        "farm_operations_income",
        "partnership_self_employment_net_earnings",
    ]
