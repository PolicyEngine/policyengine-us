from policyengine_us.model_api import *


class is_related_to_head_or_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Person is related to head or spouse"
    documentation = """
    Whether this person is related to the head or spouse of their tax unit.
    The default is true. Set it to false for a dependent who isn't related,
    and leave it true for the head and spouse themselves.

    For a federal qualifying child, as in the Child Tax Credit and the
    Earned Income Tax Credit, 26 U.S.C. 152(c)(2) counts a son, daughter,
    stepchild, brother, sister, half sibling or stepsibling, and any of
    their descendants, such as a grandchild, niece or nephew. Section
    152(f)(1) adds an adopted child, a child lawfully placed for adoption,
    and a foster child placed by an agency or a court. A cousin doesn't
    count for these credits, so set a cousin to false.

    Leave a dependent parent or grandparent true, and record them in
    is_parent_of_filer_or_spouse or is_grandparent_of_filer_or_spouse. They
    aren't qualifying children, but they can make the filer a head of
    household. So can the other relatives in section 152(d)(2)(A)-(G), such
    as an aunt, uncle or in-law.

    Benefit programs that read this variable have their own lists of
    relatives. Montana's TANF rule, for example, counts a first cousin. Set
    the value for the program being studied.

    Medicare Extra Help counts relatives by blood, adoption or marriage,
    including a supported cousin at home. When modeling taxes as well, keep
    the tax relationship here and supply part_d_lis_family_size for every
    person if the Extra Help definition gives a different family size.
    """
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/152#c_2",
        "https://www.law.cornell.edu/uscode/text/26/152#d_2",
        "https://www.law.cornell.edu/uscode/text/26/152#f_1",
        "https://secure.ssa.gov/poms.nsf/lnx/0603010038",
        "https://www.law.cornell.edu/uscode/text/26/2#b_3",
        # ARM 37.78.103, "specified caretaker relative".
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.103",
    )
    definition_period = YEAR
    default_value = True
