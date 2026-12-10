from policyengine_us.model_api import *


class ok_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ok_ui_monetarily_eligible"
    reference = "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.rtf"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance.partial
        wba_cents = np.round(
            person("ok_ui_weekly_benefit_amount", period) * 100
        ).astype(int)
        earnings_cents = np.round(
            person("ok_ui_gross_weekly_earnings", period) * 100
        ).astype(int)
        disregard_cents = int(p.disregard * 100)
        reduction = max_(earnings_cents - disregard_cents, 0)
        payable_cents = max_(wba_cents - reduction, 0)
        # 40 O.S. 2-102 rounds a payment down to the next lower dollar.
        return (payable_cents // 100) * (earnings_cents < wba_cents + disregard_cents)
