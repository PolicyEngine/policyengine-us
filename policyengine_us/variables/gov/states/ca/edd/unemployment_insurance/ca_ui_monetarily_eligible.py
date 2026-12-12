from policyengine_us.model_api import *


class ca_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for California Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.leginfo.ca.gov/pub/07-08/bill/asm/ab_0751-0800/ab_798_bill_20071005_chaptered.html",
        "https://edd.ca.gov/siteassets/files/pdf_pub_ctr/DE44.pdf#page=92",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.edd.unemployment_insurance.eligibility
        high_quarter_wages = person("ca_ui_high_quarter_wages", period)
        base_period_wages = person("ca_ui_base_period_wages", period)
        # CUIC § 1281(a): either high-quarter wages alone or the alternative
        # combination of high-quarter and total base-period wages.
        high_quarter_test = high_quarter_wages >= p.high_quarter_minimum
        alternative_test = (
            high_quarter_wages >= p.alternative_high_quarter_minimum
        ) & (base_period_wages >= p.base_period_wages_multiplier * high_quarter_wages)
        return high_quarter_test | alternative_test
