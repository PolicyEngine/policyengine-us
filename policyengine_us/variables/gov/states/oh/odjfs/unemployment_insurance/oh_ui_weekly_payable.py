from policyengine_us.model_api import *


class oh_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Ohio UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "oh_ui_monetarily_eligible"
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-4141.01",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.30",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.odjfs.unemployment_insurance.partial
        wba = person("oh_ui_weekly_benefit_amount", period)
        earnings = person("oh_ui_gross_weekly_earnings", period)
        disregard = wba * p.disregard_share
        reduction = max_(earnings - disregard, 0)
        # Round to cents before flooring to avoid float32 artifacts at
        # whole-dollar results. Earnings at or above WBA do not meet the
        # definition of partial unemployment in ORC 4141.01(N).
        payable = np.floor(np.round(max_(wba - reduction, 0), 2))
        return where(earnings < wba, payable, 0)
