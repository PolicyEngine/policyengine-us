from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class vt_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Vermont Unemployment Insurance"
    definition_period = YEAR
    reference = "https://legislature.vermont.gov/statutes/section/21/017/01338"
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dol.unemployment_insurance.eligibility
        hqw = person("vt_ui_high_quarter_wages", period)
        bpw = person("vt_ui_base_period_wages", period)
        subsequent_wages = person("vt_ui_subsequent_wages", period)
        prior_wba = person("vt_ui_prior_benefit_year_weekly_benefit_amount", period)
        high_quarter_test = hqw >= p.high_quarter_minimum
        high_quarter_cents = whole_cents(hqw)
        additional_wages_test = reaches_multiple(
            whole_cents(bpw) - high_quarter_cents,
            p.additional_wages_rate,
            high_quarter_cents,
        )
        requalification_test = (prior_wba == 0) | (
            subsequent_wages >= p.requalification_wba_multiple * prior_wba
        )
        return high_quarter_test & additional_wages_test & requalification_test
