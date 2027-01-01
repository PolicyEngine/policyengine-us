from policyengine_us.model_api import *


class ssi_rental_income(Variable):
    value_type = float
    entity = Person
    label = "Rental income that SSI counts"
    documentation = (
        "Net rental income as SSI unearned income: rent less the ordinary and "
        "necessary expenses of the same taxable year. SSA doesn't use the "
        "expenses that exceed the rent to offset other income (POMS SI "
        "00830.505 B.2), so a rental loss counts as zero and doesn't enlarge "
        "the general exclusion on wages. rental_income holds one net amount "
        "for a person, so a loss on one property still offsets a gain on "
        "another."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1121#p-416.1121(d)",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(a)",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(12)",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830505",
    )

    def formula(person, period, parameters):
        return max_(person("rental_income", period), 0)
