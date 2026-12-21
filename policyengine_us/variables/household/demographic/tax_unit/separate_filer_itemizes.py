from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
    _is_linked_marital_pair,
)
from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_itemizes import (
    _unique_ny_branch_name,
    release_ny_itemization_branch,
)


class separate_filer_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Separate filer itemizes"
    documentation = (
        "Whether the taxpayer in this tax unit has a spouse who files "
        "separately and itemizes deductions (IRC section 63(c)(6)(A)). "
        "When both separate spouses are modeled in the same linked marital "
        "unit and neither explicitly overrides this flag, infers True for a "
        "spouse whose partner itemizes federally."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/63#c_6_A"

    def formula(tax_unit, period, parameters):
        simulation = tax_unit.simulation
        if (
            getattr(simulation, "branch_name", None) in ("itemizing", "not_itemizing")
            and getattr(simulation, "parent_branch", None) is not None
        ):
            return simulation.parent_branch.calculate("separate_filer_itemizes", period)
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        if not separate.any():
            return np.zeros(tax_unit.count, dtype=bool)
        person = tax_unit.members
        head = person("is_tax_unit_head", period)
        separate_head = head & tax_unit.project(separate)
        marital_unit = person.marital_unit
        linked_heads = (
            separate_head
            & _is_linked_marital_pair(person)
            & (marital_unit.sum(separate_head) == 2)
        )
        if not linked_heads.any():
            return np.zeros(tax_unit.count, dtype=bool)
        simulation = tax_unit.simulation
        branch_name = _unique_ny_branch_name(simulation, "__fed_sfi_check")
        branch = None
        try:
            branch = get_override_branch(
                simulation,
                branch_name,
                period,
                {"separate_filer_itemizes": np.zeros(tax_unit.count, dtype=bool)},
            )
            fed_itemizes = branch.calculate("tax_unit_itemizes", period)
        finally:
            release_ny_itemization_branch(simulation, branch_name, branch)
        fed_item_head = linked_heads & tax_unit.project(fed_itemizes)
        return tax_unit.any(
            linked_heads & ((marital_unit.sum(fed_item_head) - fed_item_head) > 0)
        )
