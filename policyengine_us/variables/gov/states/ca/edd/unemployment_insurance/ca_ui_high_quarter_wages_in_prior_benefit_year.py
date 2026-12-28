from policyengine_us.model_api import *


class ca_ui_high_quarter_wages_in_prior_benefit_year(Variable):
    value_type = float
    entity = Person
    label = "California UI high quarter wages in the prior benefit year"
    documentation = """
    Pay in the calendar quarter with the most pay, counting only pay earned in,
    or paid in, the 52 weeks that began with the claimant's earlier claim. The
    test for a later benefit year reads it (Cal. Unemp. Ins. Code §§ 1277 and
    1277.1).
    - Enter the total for the same 52 weeks in
      unemployment_insurance_wages_since_prior_benefit_year, or in
      unemployment_insurance_insured_wages_since_prior_benefit_year if the jobs
      are covered. This input is the part of that total that falls in one
      quarter.
    - Those weeks nearly always start and end partway through a quarter. The
      law does not say how to treat those part quarters. The model's choice is
      to count only the part of the quarter inside the 52 weeks.
    - If pay was earned in one quarter and paid in another, the law does not
      say which quarter to use. The model counts whatever is entered.
    - Use the same rules on which pay counts as for the total. ca_ui gives
      them. Enter zero if the claimant did no work in those weeks that ca_ui
      counts.
    - A later year without its own value keeps the last one entered, in the
      same dollars.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive it from annual data. It defaults to zero.
    """
    unit = USD
    definition_period = YEAR
    # Pay in one quarter of a past benefit year, not one year's flow.
    # default_uprating.py keeps it from growing with incomes in later years.
    quantity_type = STOCK
    default_value = 0
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.1.",
        "https://cases.justia.com/california/court-of-appeal/2019-h043742.pdf#page=18",
    )
