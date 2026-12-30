from policyengine_us.model_api import *


class nc_ui_claim_month(Variable):
    documentation = """
    Calendar month in which the claim was filed, from 1 through 12. For a later
    claim, use the month that claim was filed, not the earlier one's. If
    omitted, the calculation uses the rules applicable in January.

    Months 8 through 12 use the average weekly insured wage that takes effect
    on August 1 of the simulated year, for the base-period test and the test
    for a later benefit year. Months 7 through 12 use the July unemployment
    rate for the number of weeks.

    A later year without its own value keeps the last number entered. For a
    claim filed from August to December that continues past January 1, enter 1
    for the new year, so that the wage stays the one that applied at filing.
    nc_ui says which other claims come out wrong.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "North Carolina UI claim filing month"
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html",
        "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.3.html",
    )
    defined_for = StateCode.NC
