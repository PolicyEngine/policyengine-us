from policyengine_us.model_api import *


class tn_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Tennessee UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "tn_ui_monetarily_eligible"
    reference = (
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=291",
        "https://law.justia.com/codes/tennessee/title-50/chapter-7/part-2/section-50-7-211/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.tn.dlwd.unemployment_insurance.partial
        wba = person("tn_ui_weekly_benefit_amount", period)
        earnings = person("tn_ui_gross_weekly_earnings", period)
        disregard = max_(p.disregard_amount, wba * p.disregard_rate)
        earnings_reduction = max_(earnings - disregard, 0)
        amount = np.floor(max_(wba - earnings_reduction, 0))
        # Under § 50-7-211(a), partial unemployment requires wages
        # strictly below the weekly benefit amount.
        return where(earnings < wba, amount, 0)
