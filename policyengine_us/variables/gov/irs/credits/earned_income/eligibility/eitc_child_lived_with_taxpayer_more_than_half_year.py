from policyengine_us.model_api import *


class eitc_child_lived_with_taxpayer_more_than_half_year(Variable):
    value_type = bool
    entity = Person
    label = "Child lived with the EITC filer for more than half the tax year"
    definition_period = YEAR
    default_value = True
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#d-2-B-ii",
        "https://www.law.cornell.edu/cfr/text/26/1.2-2#c_1",
        # PDF pages 9, 13
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=9",
    )
    documentation = """
    Whether this person resided with the tax unit filer for more than
    half the tax year, including applicable temporary-absence exceptions.
    Defaults to true to preserve the model's existing assumption that
    qualifying child dependents reside with their filer. Set to false
    when the child does not meet the residence-duration test. This input
    alone does not establish that the person is a qualifying child.

    Someone who was born or died during the year meets the test if they
    lived with the filer for more than half of the part of the year that
    they were alive. Leave the input true for a dependent who lived with
    the filer until dying in March.

    Head of household status reads this input too. So does the qualifying
    relative test for an unrelated person, who must also have lived with the
    filer all year (lived_with_tax_filer_all_year).
    """
