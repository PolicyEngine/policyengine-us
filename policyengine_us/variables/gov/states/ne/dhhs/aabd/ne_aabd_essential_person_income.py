from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd._essential_person_budget import (
    all_co_residents_are_approved,
)


class ne_aabd_essential_person_income(Variable):
    value_type = float
    entity = Person
    label = (
        "Available net income of approved non-spouse Nebraska AABD essential persons"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=125"
    documentation = (
        "Enter the monthly available net income of all approved non-spouse "
        "essential persons on the AABD client. Supply the amount when only some "
        "co-residents are approved or when the approved members' available net "
        "income differs from their modeled pensions. The default includes those "
        "pensions only when every co-resident is approved."
    )

    def formula(person, period):
        pension = max_(0, person("pension_income", period, options=[DIVIDE]))
        non_spouse_pensions = person.household.sum(pension) - _ssi_couple_total(
            person, period.this_year, pension
        )
        return where(
            all_co_residents_are_approved(person, period), non_spouse_pensions, 0
        )
