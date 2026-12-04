from policyengine_us.model_api import *


class ca_tanf_db_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs Disability-Based Unearned Income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/income-definitions.html"

    adds = "gov.states.ca.cdss.tanf.cash.income.sources.db_unearned"
