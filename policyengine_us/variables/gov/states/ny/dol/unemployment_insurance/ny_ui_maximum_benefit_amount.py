from policyengine_us.model_api import *


class ny_ui_maximum_benefit_amount(Variable):
    """Maximum regular benefits in a benefit year under N.Y. Labor Law § 590(4)."""

    value_type = float
    entity = Person
    label = "New York UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ny_ui_monetarily_eligible"
    reference = "https://www.nysenate.gov/legislation/laws/LAB/590"

    def formula(person, period, parameters):
        multiple = parameters(
            period
        ).gov.states.ny.dol.unemployment_insurance.mba.wba_multiple
        return multiple * person("ny_ui_weekly_benefit_amount", period)
