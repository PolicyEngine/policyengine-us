from policyengine_us.model_api import *


class ut_fep_gross_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Utah FEP gross unearned income per person"
    unit = USD
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac04_04.pdf#page=151"
    defined_for = StateCode.UT

    def formula(person, period, parameters):
        # The shared TANF income list starts in July 2010.
        sources = parameters("2010-07-01").gov.hhs.tanf.cash.income.sources
        excluded = person("ut_fep_left_out_for_ssi", period)
        return where(excluded, 0, add(person, period, sources.unearned))

    def formula_2010_07_01(person, period, parameters):
        excluded = person("ut_fep_left_out_for_ssi", period)
        return where(excluded, 0, person("tanf_gross_unearned_income", period))
