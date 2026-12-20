from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_itemizes import (
    coordinated_spouse_heads,
    get_ny_itemization_branch,
    require_matching_spouse_elections,
    restore_ny_itemization_branch,
)


class ny_itemized_election_applies(Variable):
    value_type = bool
    entity = TaxUnit
    label = "New York itemization election passes the federal and spouse rules"
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/615",
        "https://www.tax.ny.gov/pdf/2017/inc/it201i_2017.pdf#page=20",
    )

    def formula(tax_unit, period, parameters):
        elects = tax_unit("ny_itemizes", period)
        if not elects.any():
            return elects

        p = parameters(period).gov.states.ny.tax.income.deductions.itemized
        if p.federal_itemization_required:
            simulation = tax_unit.simulation
            sentinel = object()
            previous = simulation.branches.get("ny_itemizing", sentinel)
            branch = None
            try:
                branch = get_ny_itemization_branch(tax_unit, period, itemizes=True)
                elects = elects & branch.calculate("tax_unit_itemizes", period)
            finally:
                restore_ny_itemization_branch(
                    simulation, "ny_itemizing", branch, previous, sentinel
                )
        spouse_heads = coordinated_spouse_heads(tax_unit, period, elects)
        return require_matching_spouse_elections(tax_unit, elects, spouse_heads)
