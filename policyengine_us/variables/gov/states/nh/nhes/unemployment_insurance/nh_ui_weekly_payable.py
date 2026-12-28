from policyengine_us.model_api import *


class nh_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nh_ui_monetarily_eligible"
    reference = (
        "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-14.htm",
        "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-26.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.nhes.unemployment_insurance.partial
        wba = person("nh_ui_weekly_benefit_amount", period)
        # RSA 282-A:14 II computes weekly wages to the nearest dollar and counts
        # a week as partial unemployment only when they fail to equal the WBA.
        earnings = np.round(max_(person("nh_ui_gross_weekly_earnings", period), 0))
        partially_unemployed = earnings < wba
        # RSA 282-A:14 III(a) rounds 30 percent of WBA to the nearest dollar.
        # NHES 0177 supplies the tie convention for every scheduled WBA whose
        # 30% disregard ends in $0.50: ties round down except the $405 WBA.
        unrounded_disregard = wba * p.disregard_rate
        is_half_dollar = np.isclose(unrounded_disregard % 1, 0.5)
        tied_disregard = where(
            wba == p.half_dollar_round_up_wba,
            np.ceil(unrounded_disregard),
            np.floor(unrounded_disregard),
        )
        disregard = where(is_half_dollar, tied_disregard, np.round(unrounded_disregard))
        reduction = max_(earnings - disregard, 0)
        return where(partially_unemployed, max_(wba - reduction, 0), 0)
