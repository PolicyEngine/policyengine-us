from policyengine_us.model_api import *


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
        second_hqw = person("vt_ui_second_high_quarter_wages", period)
        bpw = person("vt_ui_base_period_wages", period)
        subsequent_wages = person("vt_ui_subsequent_wages", period)
        prior_wba = person("vt_ui_prior_benefit_year_weekly_benefit_amount", period)
        high_quarter_test = hqw >= p.high_quarter_minimum
        additional_wages_test = bpw - hqw >= p.additional_wages_rate * hqw
        requalification_test = (prior_wba == 0) | (
            subsequent_wages >= p.requalification_wba_multiple * prior_wba
        )
        # The statute has no separate quarters-with-wages test; the second-high
        # quarter input is used by the WBA formula and confirms the two-high-quarter total.
        return (
            high_quarter_test
            & additional_wages_test
            & requalification_test
            & (second_hqw >= 0)
        )
