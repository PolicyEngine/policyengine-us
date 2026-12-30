from policyengine_us.model_api import *


class wi_medicaid_worker_prior_fpl(Variable):
    entity = Person
    value_type = bool
    definition_period = MONTH
    defined_for = StateCode.WI
    label = "Wisconsin MAPP still uses last year's poverty guideline"
    documentation = (
        "Report the actual CARES schedule if the state applies its new "
        "poverty guideline in a different month from the usual one. "
        "The Social Security COLA disregard ends at the same time."
    )
    reference = (
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/15/15.3.htm#15.3.35",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/39/39.5.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.WI
        continuing = person("medicaid_worker_buy_in_continuing", period)
        update = where(continuing, p.continuing_fpl_month, p.initial_fpl_month)
        return period.start.month < update
