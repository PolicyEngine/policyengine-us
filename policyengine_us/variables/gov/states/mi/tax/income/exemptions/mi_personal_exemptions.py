from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    unclaimable_unrelated_person,
)


class mi_personal_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan personal and stillborn exemptions"
    defined_for = StateCode.MI
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30",
        "https://www.legislature.mi.gov/Publications/TaxpayerGuide.pdf",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.tax.income.exemptions

        # MCL 206.30(2): one exemption for each taxpayer and each dependent.
        excluded = tax_unit.sum(
            unclaimable_unrelated_person(tax_unit.members, period, parameters)
        )
        exemptions = add(
            tax_unit, period, ["tax_unit_size", "tax_unit_stillborn_children"]
        )
        return max_(exemptions - excluded, 0) * p.personal
