from policyengine_us.model_api import *


class va_ui_second_high_quarter_wages(Variable):
    documentation = """
    Insured wages paid in the second-highest quarter of the regular base
    period.

    Count and leave out the same wages as in va_ui_base_period_wages. In short:
    count federal service assigned to Virginia on a claim based on it (that
    input says which military amount to enter), and leave out other states',
    federal and military wages that an earlier claim already used. Put back pay
    in the quarters in which it would have been earned, and severance on the
    last day of work unless the employer allocates it otherwise.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes.

    This is a direct input because PolicyEngine cannot derive quarterly wages
    from annual data.
    """

    value_type = float
    entity = Person
    label = "Virginia UI second-high-quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-602/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-229/",
        "https://law.lis.virginia.gov/admincode/title16/agency5/chapter70/section20/",
        "https://vec.virginia.gov/unemployed/benefits-information",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
