from policyengine_us.model_api import *


def subsidy_in_effect(population, name, period, parameters):
    """Whether a subsidy variable still pays: neither a reform's
    neutralize_variable nor its gov.abolitions switch has turned it off.

    A provider absorbs charges under a subsidy program's rules only while the
    program pays, so a reform that repeals the subsidy removes the charges the
    provider would have absorbed along with it. Repeal can come through either
    route, and both leave the subsidy variable at zero.
    """
    variable = population.simulation.tax_benefit_system.get_variable(name)
    if variable is None or variable.is_neutralized:
        return False
    return not parameters(period).gov.abolitions[name]


class child_care_charges_providers_absorb(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "Child care charges providers absorb under subsidy rules"
    documentation = (
        "Charges above a child care subsidy program's rate that the program's "
        "rules bar the provider from collecting from the family. A reform "
        "that repeals child_care_subsidies, or a state program's own "
        "subsidy, removes these charges with it."
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        if not subsidy_in_effect(spm_unit, "child_care_subsidies", period, parameters):
            return spm_unit.filled_array(0)
        return add(spm_unit, period, ["co_ccap_charges_above_rate"])
