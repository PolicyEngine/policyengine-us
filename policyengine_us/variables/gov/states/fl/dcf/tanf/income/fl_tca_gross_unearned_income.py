from policyengine_us.model_api import *


class fl_tca_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Florida TCA gross unearned income per person"
    unit = USD
    definition_period = MONTH
    reference = "https://www.flsenate.gov/Laws/Statutes/2009/414.085"
    defined_for = StateCode.FL

    def formula_2010_01_01(person, period, parameters):
        # Use the first modeled TANF source list for January through June 2010.
        sources = parameters("2010-07-01").gov.hhs.tanf.cash.income.sources
        return add(person, period, sources.unearned)

    def formula_2010_07_01(person, period, parameters):
        return person("tanf_gross_unearned_income", period)
