from policyengine_us.model_api import *


class nd_tanf_child_support_received(Variable):
    value_type = float
    entity = Person
    label = "Child support received in the North Dakota TANF benefit month"
    documentation = "Available child support in the month. Unreported months use one-twelfth of annual child_support_received."
    unit = USD
    definition_period = MONTH
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=35"
    defined_for = StateCode.ND

    def formula(person, period, parameters):
        reported = person("nd_tanf_reported_child_support_received", period)
        annual = person("child_support_received", period.this_year)
        return max_(where(reported == -1, annual / 12, reported), 0)
