from policyengine_us.model_api import *


class ar_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Arkansas UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AR
    reference = (
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2023R%2FPublic%2FACT196.pdf#page=2",
        "https://getpocketlaw.com/law/state_arkansas/section-11-10-504-maximum-benefits-payable_5b409d20ca01",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dws.unemployment_insurance.mba
        weekly_benefit_amount = person("ar_ui_weekly_benefit_amount", period)
        base_period_wages = max_(person("ar_ui_base_period_wages", period), 0)
        unrounded_amount = min_(
            p.max_weeks * weekly_benefit_amount,
            p.base_period_wages_share * base_period_wages,
        )
        # Ark. Code § 11-10-504(b) rounds the total upward to the next WBA.
        return np.ceil(unrounded_amount / weekly_benefit_amount) * weekly_benefit_amount
