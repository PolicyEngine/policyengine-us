from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class id_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Idaho UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dol.unemployment_insurance.wba
        # Whole cents, as the eligibility tests read these wages.
        high_quarter_cents = whole_cents(
            claim_wages(person)("id_ui_high_quarter_wages", period)
        )
        return min_(
            max_(np.floor(high_quarter_cents / (p.divisor * 100)), p.minimum),
            p.maximum,
        )
