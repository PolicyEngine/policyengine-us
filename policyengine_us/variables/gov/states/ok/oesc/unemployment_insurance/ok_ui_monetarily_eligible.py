from policyengine_us.model_api import *


class ok_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Oklahoma UI monetary eligibility requirements"
    definition_period = YEAR
    defined_for = StateCode.OK
    reference = "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.rtf"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance.eligibility
        taxable = person("ok_ui_base_period_taxable_wages", period)
        total = person("ok_ui_base_period_wages", period)
        high = person("ok_ui_high_quarter_wages", period)
        standard_test = (taxable >= p.minimum_taxable_wages) & (
            total >= p.high_quarter_multiple * high
        )
        alternative_wage_test = (taxable > 0) & (total >= p.taxable_wage_base)
        return standard_test | alternative_wage_test
