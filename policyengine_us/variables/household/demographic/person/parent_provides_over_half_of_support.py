from policyengine_us.model_api import *


class parent_provides_over_half_of_support(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Parent at home provides over half of this person's support"
    documentation = """
    Whether a parent who lives with this person all year provides over half
    of this person's support for the year. Name the parent in parent_1_id or
    parent_2_id, and give both people a person_id. A step parent or adoptive
    parent counts. A foster parent doesn't.

    It lets a widowed parent qualify for surviving spouse filing status
    through a son or daughter who isn't an ordinary dependent, because they
    file their own return or a joint return, or because their gross income is
    at or over the limit for a qualifying relative. IRC 2(a)(1)(B) sets aside
    the child's gross income and joint return, but not the support test. A
    child who is a dependent in the parent's tax unit under the ordinary
    rules doesn't need this input.

    Medicare Extra Help also counts such a child in the family size of the
    parent at home (part_d_lis_family_size).

    Leave it false when someone else claims this person as a dependent, for
    example the other parent under IRC 152(e). If two named parents live with
    this person, set it to true only when the widowed parent provides the
    support.
    """
    default_value = False
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/2#a_1_B",
        "https://www.law.cornell.edu/uscode/text/26/152#d_1_C",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=11",
    )
