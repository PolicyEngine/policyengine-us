from policyengine_us.model_api import *


class wv_medicaid_worker_between_reviews(Variable):
    entity = Person
    value_type = bool
    label = "West Virginia M-WIN member between redeterminations"
    definition_period = MONTH
    documentation = (
        "A continuing member keeps the prior income determination until "
        "the scheduled or early redetermination reported as the review month. "
        "An interim premium reduction need not trigger a redetermination."
    )
    # PDF pages 2131,2145,2149
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=2131"
    defined_for = StateCode.WV

    def formula(person, period, parameters):
        return (
            person("medicaid_worker_buy_in_continuing", period)
            & ~person("medicaid_worker_buy_in_initial_month", period)
            & ~person("medicaid_worker_buy_in_review_month", period)
        )
