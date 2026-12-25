from policyengine_us.model_api import *


class ssi_countable_rental_income(Variable):
    value_type = float
    entity = Person
    label = "SSI net rental income"
    documentation = (
        "Rental income that SSI counts as unearned income: the net amount, "
        "and zero when the expenses are above the rent. A rental loss never "
        "offsets other income or enlarges the exclusion on wages, because "
        "unearned income doesn't fall below zero. A loss from "
        "self-employment is part of earned income and isn't in this amount."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1121#p-416.1121(d)",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(a)",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830505",
    )

    def formula(person, period, parameters):
        return max_(person("rental_income", period), 0)
