from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_child_support_income import (
    allocate_support,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    _whole_monthly_dollars,
    whole_dollar_income,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._ssi import receives_ssi


class hi_tanf_gross_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Hawaii TANF gross unearned income per person"
    unit = USD
    definition_period = MONTH
    # HAR 17-676-50
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=31"
    defined_for = StateCode.HI

    def formula(person, period, parameters):
        counted = person("hi_tanf_unit_member", period) | person(
            "hi_tanf_deeming_spouse", period
        )
        transferred = person("hi_tanf_child_support_transferred", period).astype(
            np.float64
        )
        unearned = whole_dollar_income(
            person, period, parameters, "unearned", transferred
        )
        # Support that a person on SSI holds for a child counts for the child.
        # Move what is left after the part that went to the department.
        receipts = (
            person("child_support_received", period.this_year).astype(np.float64)
            / MONTHS_IN_YEAR
        )
        kept = receipts - np.clip(np.round(transferred, 2), 0, max_(receipts, 0))
        attributed = allocate_support(
            person, period, kept, receives_ssi(person, period)
        )
        unearned = unearned + (
            _whole_monthly_dollars(attributed) - _whole_monthly_dollars(kept)
        )
        return where(counted, unearned, 0)
