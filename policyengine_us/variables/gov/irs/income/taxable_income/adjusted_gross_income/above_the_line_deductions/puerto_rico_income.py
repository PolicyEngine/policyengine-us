from policyengine_us.model_api import *


class puerto_rico_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Income from Puerto Rico"
    unit = USD
    documentation = (
        "Puerto Rico-source income of the filer and spouse only, if bona fide "
        "residents. For a dependent who is a bona fide resident of Puerto Rico "
        "all year, omit Puerto Rico-source income from the dependent's own "
        "inputs, except pay as an employee of the United States (IRC 933(1)). "
        "Keep those amounts if the simulation also needs the dependent's "
        "Puerto Rico tax, which uses the same inputs."
    )
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s933/"
