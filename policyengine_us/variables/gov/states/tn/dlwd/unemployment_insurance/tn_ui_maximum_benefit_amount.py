from policyengine_us.model_api import *


class tn_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Tennessee UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "tn_ui_monetarily_eligible"
    reference = (
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=292",
    )

    def formula_2026(person, period, parameters):
        # § 50-7-301(d)(2) replaces the former 26-week/one-fourth-of-wages
        # cap for benefit years beginning on or after December 1, 2023.
        # § 50-7-301(d)(3)(A) rounds total benefits down to a whole dollar.
        max_weeks = person("tn_ui_max_weeks", period)
        wba = person("tn_ui_weekly_benefit_amount", period)
        return np.floor(max_weeks * wba)
