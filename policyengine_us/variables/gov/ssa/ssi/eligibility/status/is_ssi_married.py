from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_established_marriage,
)


class is_ssi_married(Variable):
    value_type = bool
    entity = Person
    label = "Is married for SSI's child definitions"
    documentation = (
        "Whether a marital unit or a tax unit's head and spouse roles "
        "establish this person's marriage, including to a spouse who lives "
        "apart. SSI does not treat a married person as a child."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1806",
        "https://www.ecfr.gov/current/title-20/section-416.1856",
    )

    def formula(person, period, parameters):
        return _ssi_established_marriage(person, period)
