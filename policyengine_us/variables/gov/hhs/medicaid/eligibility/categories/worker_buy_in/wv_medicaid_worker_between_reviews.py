from policyengine_us.model_api import *


class wv_medicaid_worker_between_reviews(Variable):
    entity = Person
    value_type = bool
    label = "West Virginia M-WIN member between redeterminations"
    definition_period = MONTH
    documentation = (
        "A continuing member keeps the prior income determination until "
        "review. Enter false for each redetermination, including an early "
        "one, and report any applicable premium review separately."
    )
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=2149"
    defined_for = StateCode.WV

    def formula(person, period, parameters):
        return person("medicaid_worker_buy_in_continuing", period) & ~person(
            "medicaid_worker_buy_in_initial_month", period
        )
