from policyengine_us.model_api import *


def deduction_status(tax_unit, period, parameters, name):
    """Distinguish a repeal from an override that Core must evaluate."""
    simulation = tax_unit.simulation
    variable = simulation.get_holder(name).variable
    if variable.is_neutralized or parameters(period).gov.abolitions[name]:
        return "disabled"
    if (
        variable.defined_for is not None
        or has_input_for_period(simulation, name, period)
        # Core also computes deductions from declarative lists.
        or (
            variable.get_formula(period) is None
            and variable.adds is None
            and variable.subtracts is None
        )
    ):
        return "stored"
    return "active"


def calculate_itemized_deduction_before_rounding(tax_unit, period, parameters, name):
    # Core stores each result as float32. Evaluate the active formula directly
    # when its result is an intermediate in another section 68 calculation.
    # Read the stored value through Core so overrides stay dependencies.
    stored = tax_unit(name, period)
    formula = tax_unit.simulation.get_holder(name).variable.get_formula(period)
    if (
        formula is None
        or deduction_status(tax_unit, period, parameters, name) != "active"
    ):
        return stored
    if formula.__code__.co_argcount == 2:
        return formula(tax_unit, period)
    return formula(tax_unit, period, parameters)


class itemized_taxable_income_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Itemized taxable income deductions"
    unit = USD
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        total_deductions = tax_unit("total_itemized_taxable_income_deductions", period)
        limitation = parameters(period).gov.irs.deductions.itemized.limitation
        reduction_name = "itemized_taxable_income_deductions_reduction"
        if limitation.applies and limitation.obbb.applies:
            reduction = calculate_itemized_deduction_before_rounding(
                tax_unit, period, parameters, reduction_name
            )
        else:
            reduction = tax_unit(reduction_name, period)
        return max_(0, total_deductions - reduction)
