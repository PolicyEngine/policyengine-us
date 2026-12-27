from policyengine_us.model_api import *


class va_ui_quarters_with_wages(Variable):
    documentation = """
    Count of Virginia UI base-period quarters with insured wages.

    Use the same wages as in va_ui_base_period_wages. In short: count a quarter
    with federal service assigned to Virginia on a claim based on it, and leave
    out a quarter whose only wages are other states', federal or military wages
    that an earlier claim already used. Back pay belongs to the quarters in
    which it would have been earned, and severance to the last day of work
    unless the employer allocates it otherwise.

    For a claim that continues past January 1, keep the same number. A later
    year without its own value keeps the last one entered.

    This is a direct input because PolicyEngine cannot derive which quarters
    have wages from annual data.
    """

    value_type = int
    entity = Person
    label = "Virginia UI quarters with wages"
    unit = "quarter"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-612/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-229/",
        "https://law.lis.virginia.gov/admincode/title16/agency5/chapter70/section20/",
        "https://vec.virginia.gov/unemployed/benefits-information",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
