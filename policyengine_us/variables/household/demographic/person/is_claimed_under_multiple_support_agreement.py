from policyengine_us.model_api import *


class is_claimed_under_multiple_support_agreement(Variable):
    value_type = bool
    entity = Person
    label = "Is claimed as a dependent under a multiple support agreement"
    definition_period = YEAR
    documentation = """
    Whether the tax filer claims this person as a dependent under a multiple
    support agreement (Form 2120). Set it to true only if every condition in
    IRC 152(d)(3) holds: no one person provided over half of the person's
    support, people who could each otherwise claim them together provided
    over half, the filer provided over 10 percent, and every other such
    person who provided over 10 percent signed a statement that they won't
    claim them. The person then meets the qualifying relative support test
    but can't make the filer a head of household (IRC 2(b)(3)(B)(ii)).
    """
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/152#d_3",
        "https://www.law.cornell.edu/uscode/text/26/2#b_3_B_ii",
        "https://www.law.cornell.edu/cfr/text/26/1.152-3",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=21",
    )
