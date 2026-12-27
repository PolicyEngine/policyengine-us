from policyengine_us.model_api import *


class oh_ui_qualifying_weeks(Variable):
    documentation = """
    Number of calendar weeks in the new claim's base period with remuneration
    earned or paid in covered employment, as defined by ORC 4141.01(O)(1).
    - After an earlier Ohio benefit year: leave out weeks in any quarter that
      was in that year's base period, regular or alternate (ORC
      4141.01(Q)(2)), as for oh_ui_base_period_wages. Include other weeks in
      this base period, even from before that year began.
    - Covered work: jobs under Ohio's unemployment law. On a claim based on
      federal civilian or military service, also count weeks of the service
      assigned to Ohio (5 U.S.C. 8502(b) and 8521(b)).
    - Weeks without work: a week to which notice, separation, vacation or
      holiday pay is allocated can count here (ORC 4141.31(A)). The model does
      not count such weeks in
      unemployment_insurance_insured_weeks_since_prior_benefit_year, so the two
      counts can differ.
    - A later year without its own value keeps the last number entered.

    PolicyEngine cannot derive this from annual data, so this is a direct
    input; populate it through the household calculator or a test fixture.
    """

    value_type = int
    entity = Person
    label = "Ohio UI base period qualifying weeks"
    unit = "week"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-4141.01",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.31",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
