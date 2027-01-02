from policyengine_us.model_api import *


class ri_property_tax_credit_claimant(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Selected Rhode Island property tax relief claimant"
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm",
        "https://tax.ri.gov/sites/g/files/xkgbur541/files/2026-01/2025%201040H_w.pdf#page=3",
    )
    defined_for = StateCode.RI

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        head = person("is_tax_unit_head", period)
        potential = person.tax_unit("ri_property_tax_credit_potential", period)
        elected = person.tax_unit("ri_property_tax_credit_elected", period)
        # Count each eligible tax unit once. Section 44-33-3(1) lets the
        # household choose. Among owners or among renters the choice doesn't
        # change the amount. Without a choice, or with several, the first tax
        # unit head in household member order with the largest positive claim
        # gets it.
        on_contract = person.tax_unit(
            "ri_property_tax_credit_rents_on_contract", period
        )
        positive = head & (potential > 0)
        candidate = positive & ~on_contract
        chosen = candidate & elected
        competing = where(person.household.any(chosen), chosen, candidate)
        rank = person.get_rank(person.household, -potential, condition=competing)
        return tax_unit.any((positive & on_contract) | (competing & (rank == 0)))
