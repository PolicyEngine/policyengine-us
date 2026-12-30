from policyengine_us.model_api import *


class filer_basic_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Filers' basic income"
    unit = USD
    documentation = (
        "The portion of basic_income received by the tax unit's non-dependent "
        "filers (head and spouse). Dependents' per-person basic income stays "
        "on their own return (dependent_adjusted_gross_income) when taxable."
    )
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        on_return = on_federal_return(person, period)
        return tax_unit.sum(on_return * person("basic_income_person", period))
