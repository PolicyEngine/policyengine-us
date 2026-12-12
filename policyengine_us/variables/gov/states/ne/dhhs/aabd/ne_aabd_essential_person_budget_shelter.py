from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.aabd._essential_person_budget import (
    all_co_residents_are_approved,
)


class ne_aabd_essential_person_budget_shelter(Variable):
    value_type = float
    entity = Person
    label = "Shelter paid by the Nebraska AABD essential person budget"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = (
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=123",
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=129",
    )
    documentation = (
        "Enter the monthly eligible shelter expense paid by the AABD budget "
        "on the client. By default the model includes the client's rent and "
        "property taxes, and adds co-residents' rent when all are approved. "
        "SPM unit mortgage payments and insurance count when the budget "
        "covers the unit. "
        "Supply the budget total when some co-residents are approved and share "
        "shelter costs, or when property taxes or insurance are already included "
        "in the mortgage payment."
    )

    def formula(person, period):
        all_approved = all_co_residents_are_approved(person, period)
        rent = max_(0, person("rent", period, options=[DIVIDE]))
        budget_rent = where(all_approved, person.household.sum(rent), rent)
        property_taxes = person("real_estate_taxes", period, options=[DIVIDE])
        shared_home_costs = add(
            person.spm_unit,
            period,
            ["mortgage_payments", "homeowners_insurance"],
            options=[DIVIDE],
        )
        covers_spm_unit = all_approved | (person.spm_unit.nb_persons() == 1)
        return (
            budget_rent + property_taxes + where(covers_spm_unit, shared_home_costs, 0)
        )
