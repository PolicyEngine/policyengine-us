from policyengine_us.model_api import *


class ca_tanf_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs gross earned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/income-definitions.html"

    adds = ["ca_tanf_earned_income_person"]
