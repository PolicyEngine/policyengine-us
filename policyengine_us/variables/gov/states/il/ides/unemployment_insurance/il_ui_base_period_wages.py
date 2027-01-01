from policyengine_us.model_api import *


class il_ui_base_period_wages(Variable):
    documentation = """
    Total insured wages paid during the regular four-quarter base period, the
    first four of the last five completed calendar quarters before the benefit
    year began.

    This is a direct input that PolicyEngine cannot derive from annual data.
    It leaves out wages already used to establish a prior claim on which
    benefits were paid (820 ILCS 405/237(A)). It keeps wages that a claim
    used if that claim paid nothing, and wages paid after the quarters that a
    paid claim used, even if they were paid before that claim was filed. A
    paid claim set up on the alternate base period used the last four completed
    quarters before it (§ 237(C)), so leave those out.

    On a claim based on federal civilian or military service, include the
    service assigned to Illinois. Section 222 leaves it out of "employment",
    but it counts as if the state's law covered it (5 U.S.C. §§ 8502(b) and
    8521(b)). For military service, enter the pay and allowances in the
    federal schedule that § 8521(a)(2) describes, not actual pay or basic pay
    alone. Use the pay grade at the latest discharge or release, and the
    schedule that applied when the first claim for the new benefit year was
    filed.

    Follow the same rules in il_ui_high_quarter_wages and
    il_ui_second_high_quarter_wages.
    """

    value_type = float
    entity = Person
    label = "Illinois UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.IL
    reference = (
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K237.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K403.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K500.html",
        "https://ftp.ilga.gov/ILCS/Ch%200820/Act%200405/082004050K222.html",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
