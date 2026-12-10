from policyengine_us.model_api import *


class sc_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "South Carolina UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "sc_ui_monetarily_eligible"
    reference = (
        "https://www.scstatehouse.gov/code/t41c027.php",
        "https://www.scstatehouse.gov/code/t41c035.php",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dew.unemployment_insurance.partial
        wba = person("sc_ui_weekly_benefit_amount", period)
        earnings = person("sc_ui_gross_weekly_earnings", period)
        # § 41-35-60 disregards a quarter of WBA and subtracts excess
        # wages dollar for dollar, rounding the remaining benefit down.
        reduction = max_(earnings - wba * p.disregard_rate, 0)
        payable = np.floor(max_(wba - reduction, 0))
        # § 41-27-370(1): a week with earnings at or above WBA is not
        # a week of unemployment, regardless of the earnings disregard.
        return where(earnings < wba, payable, 0)
