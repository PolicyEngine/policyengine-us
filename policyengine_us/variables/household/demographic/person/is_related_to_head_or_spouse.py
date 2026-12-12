from policyengine_us.model_api import *


class is_related_to_head_or_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Person is related to head or spouse"
    documentation = (
        "Whether the person is related to the head or spouse of their tax "
        "unit. Several federal and state programs read it, and two of their "
        "definitions of a relative differ in breadth. Medicare Part D Extra "
        "Help family size treats anyone related by blood, adoption, or "
        "marriage as a relative (SSA POMS HI 03010.038 B.7). "
        "Head of household filing status counts a qualifying relative only "
        "through a relationship listed in 26 U.S.C. 152(d)(2)(A) through "
        "(G), not through household membership under 152(d)(2)(H) (26 "
        "U.S.C. 2(b)(3)(B)(i)). A cousin who lives with the filer, for "
        "example, is a relative for Extra Help but cannot make the filer a "
        "head of household: true follows the Extra Help definition for such "
        "a person and false follows the head of household definition."
    )
    definition_period = YEAR
    default_value = True
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0603010038",
        "https://www.law.cornell.edu/uscode/text/26/152#d_2",
        "https://www.law.cornell.edu/uscode/text/26/2#b_3",
    )
