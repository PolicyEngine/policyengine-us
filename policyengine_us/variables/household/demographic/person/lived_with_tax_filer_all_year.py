from policyengine_us.model_api import *


class lived_with_tax_filer_all_year(Variable):
    value_type = bool
    entity = Person
    label = "Lived with the tax filer all year as a member of the household"
    definition_period = YEAR
    default_value = True
    documentation = """
    Whether this person lived in the tax filer's home, as a member of the
    household, for the whole tax year. A dependent who isn't related to the
    filer must do so to be a qualifying relative (IRC 152(d)(2)(H)). The
    default is true.

    Set it to false for someone who moved in or out during the year. Leave it
    true for someone who was born or died during the year, if they lived there
    for all of the year that they were alive. Temporary absences, such as for
    illness, school or military service, don't count against them.

    The test also fails for someone whose
    eitc_child_lived_with_taxpayer_more_than_half_year is false.
    """
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/152#d_2_H",
        "https://www.law.cornell.edu/cfr/text/26/1.152-1#b",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=19",
    )
