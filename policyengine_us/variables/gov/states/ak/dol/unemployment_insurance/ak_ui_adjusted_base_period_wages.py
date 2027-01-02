from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class ak_ui_adjusted_base_period_wages(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI adjusted base-period wages"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AK
    reference = ("https://www.akleg.gov/basis/statutes.asp#23.20.350",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.eligibility
        # Work in whole cents before comparing, subtracting and multiplying.
        wages = whole_cents(claim_wages(person)("ak_ui_base_period_wages", period))
        high = whole_cents(claim_wages(person)("ak_ui_high_quarter_wages", period))
        concentrated = reaches_multiple(high, p.high_quarter_concentration, wages)
        outside_high = (wages - high) * p.concentrated_wage_multiplier
        return where(concentrated, outside_high, wages) / 100
