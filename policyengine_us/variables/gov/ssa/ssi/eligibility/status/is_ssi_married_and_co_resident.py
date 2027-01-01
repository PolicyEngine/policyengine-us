from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_established_marriage,
)


class is_ssi_married_and_co_resident(Variable):
    value_type = bool
    entity = Person
    label = "Is married for SSI's child definitions and lives with the spouse"
    documentation = (
        "is_ssi_married, counting only a spouse in the same household. "
        "Missouri's Medicaid parental deeming uses this narrower test."
    )
    definition_period = YEAR
    reference = "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0805-000-00/0805-020-00/0805-020-05-definition-of-living-with-a-parent/"

    def formula(person, period, parameters):
        return _ssi_established_marriage(person, period, co_resident=True)
