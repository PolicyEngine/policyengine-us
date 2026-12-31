from policyengine_us.model_api import *


class ssi_absence_from_us_exception_applies(Variable):
    value_type = bool
    entity = Person
    label = "Meets an exception to the SSI rule for absence from the United States"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382#f",
        "https://www.law.cornell.edu/uscode/text/42/1382c#a_1_B",
        "https://www.ecfr.gov/current/title-20/section-416.216",
        "https://secure.ssa.gov/poms.nsf/lnx/0500501410",
    )
    documentation = """
    True when an absence from the United States does not end SSI eligibility:
    a child who is a U.S. citizen living with a parent in the U.S. Armed
    Forces on permanent duty ashore outside the United States (42 U.S.C.
    1382c(a)(1)(B)(ii)), or, for up to one year, a recipient studying abroad
    in an educational program described in 42 U.S.C. 1382(f)(2).
    """
