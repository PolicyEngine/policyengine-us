from policyengine_us.model_api import *


class ma_ui_base_period_wages(Variable):
    documentation = """
    Qualifying wages paid in the four completed base-period quarters. Leave
    out wages already used to establish an earlier claim, which § 1(a) of
    M.G.L. c. 151A bars from being used again; pay for work that chapter 151A
    does not cover, except federal civilian or military service assigned to
    Massachusetts, which counts as if it were covered on a claim based on that
    service (5 U.S.C. §§ 8502(b) and 8521; ma_ui says which military amount to
    enter); pay for work done without the immigration status that
    § 25(h) requires; and, if the claim is filed outside the season, pay from
    seasonal employment (§ 24A(a)). Leave them out of the other three
    base-period inputs too: ma_ui_high_quarter_wages,
    ma_ui_second_high_quarter_wages and ma_ui_quarters_with_wages.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Massachusetts UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section1",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section24",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section24A",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section25",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
    defined_for = StateCode.MA
