from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    countable,
)


class medicaid_worker_buy_in_countable_income(Variable):
    entity = Person
    value_type = float
    label = "Monthly countable income under the state Medicaid worker buy-in"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Enter state-calculated income when evidence changes the unit, "
        "attribution, or special disregards. Separate gross and unearned income "
        "screens still apply. In Virginia supply each person's countable "
        "share of the entry budget. The joint test adds both amounts."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work",
        "https://regulations.delaware.gov/api/AdminCode/title16/17000/086180de-8207-4668-98f2-e9f0407e3518#page=11",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
        "https://regulations.justia.com/states/alaska/title-7/part-7/chapter-100/article-8/section-7-aac-100-426/",
    )

    def formula(person, period, parameters):
        return countable(person, period, parameters)
