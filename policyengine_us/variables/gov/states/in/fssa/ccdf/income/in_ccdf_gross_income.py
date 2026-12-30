from policyengine_us.model_api import *


class in_ccdf_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Indiana CCDF gross countable income"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=29"
    )

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states["in"].fssa.ccdf.income.sources
        # Preserve the original order of aggregation for the unit total.
        total = add(spm_unit, period, sources)
        person = spm_unit.members
        outside = person("in_ccdf_is_outside_family", period)
        return total - spm_unit.sum(outside * add(person, period, sources))
