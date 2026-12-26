from policyengine_us.model_api import *


class pell_grant_started_after_acp_ended(Variable):
    value_type = bool
    entity = Person
    label = "First Pell Grant is for an award year after the Affordable Connectivity Program ended"
    documentation = (
        "Enter true for 2024 when the person's first Pell Grant is for 2024-25. "
        "That award year began on July 1, 2024, and the program ended on June 1. "
        "False, the default, lets the year's Pell Grant qualify the household, as "
        "for a student who also had a grant for 2023-24."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://uscode.house.gov/us/usc/t47/s1752/#a_6_C",
        "https://www.law.cornell.edu/cfr/text/34/600.2",
        "https://www.fcc.gov/acp",
    )
