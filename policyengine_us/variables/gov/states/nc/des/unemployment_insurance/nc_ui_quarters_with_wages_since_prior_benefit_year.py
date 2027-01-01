from policyengine_us.model_api import *


class nc_ui_quarters_with_wages_since_prior_benefit_year(Variable):
    documentation = """
    Number of calendar quarters in which the claimant was paid insured wages,
    from the first day of the prior benefit year to the day before the new
    claim was filed. G.S. 96-14.1(b) asks a claimant with an earlier benefit
    year for wages in at least two.
    - Count the same pay as in
      unemployment_insurance_insured_wages_since_prior_benefit_year, by when it
      was paid. nc_ui says which earlier year, dates and wages to use, and
      where back pay for a discharge goes.
    - A quarter only partly between those dates counts if wages were paid in
      that part. The statute does not settle that, so it is the model's choice.
      The number can be more than four.
    - Do not enter nc_ui_quarters_with_wages here. That input counts
      base-period quarters, which can hold pay from before the earlier year
      began and leave out later pay.

    Enter it whenever unemployment_insurance_has_prior_benefit_year or
    unemployment_insurance_received_in_prior_benefit_year is true: a claimant
    with an earlier year and zero here gets no benefits. A later year without
    its own value keeps the last number entered.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = int
    entity = Person
    label = "North Carolina UI quarters with wages since the prior benefit year began"
    definition_period = YEAR
    default_value = 0
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.1.html"
    defined_for = StateCode.NC
