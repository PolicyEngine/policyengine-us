from policyengine_us.model_api import *


class is_separated_under_decree(Variable):
    value_type = bool
    entity = Person
    label = "Legally separated under a decree of divorce or separate maintenance"
    documentation = """
    Whether the person is legally separated from their spouse under a decree
    of divorce or of separate maintenance. IRC 7703(a)(2) treats such a
    person as not married. A written separation agreement without a decree
    does not count.
    Defaults to false because survey data cannot tell a decree from an
    informal separation, so is_separated alone keeps the married reading
    for the EITC and Income-Contingent Repayment. The EITC marital test
    (IRC 32(d)), the Medicaid test of whether a dependent must file, New
    Jersey's separate-filer rule, Wisconsin's unemployment compensation
    subtraction, Colorado's Old Age Pension, Idaho's cash assistance (TAFI),
    the Income-Contingent Repayment table for a borrower claimed as a
    dependent, and SSI's test of whether a spouse in the armed forces who
    lived apart all year counts as living at home read this input.
    In the federal EITC test, the part for separate returns reads it only from
    2021, and the part for spouses who head two returns reads it in every
    year. Head-of-household eligibility also reads it, so a brother, sister,
    niece, nephew or grandchild can qualify the filer under IRC 2(b). Filing
    status reads it only to leave a couple under a decree out of
    files_apart_from_resident_spouse. Other rules do not read it yet.
    """
    definition_period = YEAR
    default_value = False
    reference = "https://www.law.cornell.edu/uscode/text/26/7703#a_2"
