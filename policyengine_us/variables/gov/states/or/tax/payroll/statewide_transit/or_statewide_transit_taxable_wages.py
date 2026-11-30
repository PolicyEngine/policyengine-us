from policyengine_us.model_api import *


class or_statewide_transit_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Oregon statewide transit taxable wages"
    documentation = (
        "Wages subject to Oregon statewide transit tax withholding, following "
        "the income tax withholding wage base. For 2018, supply wages paid "
        "from July through December. The fallback assumes even pay throughout "
        "the year."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        wages = person("irs_employment_income", period)
        # Withholding began July 1, 2018.
        share = where(period.start.year == 2018, 0.5, 1)
        return wages * share
