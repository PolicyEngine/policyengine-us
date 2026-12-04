from policyengine_us.model_api import *


class ca_tanf_earned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "California CalWORKs gross earned income per person"
    unit = USD
    defined_for = StateCode.CA
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/income-definitions.html"

    adds = "gov.states.ca.cdss.tanf.cash.income.sources.earned"
