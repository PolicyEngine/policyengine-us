from policyengine_us.model_api import *


class il_bap_railroad_social_security_equivalent(Variable):
    value_type = float
    default_value = -1
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Social Security equivalent of Tier I railroad benefits for Illinois Benefit Access"
    documentation = (
        "Enter only the Social Security equivalent portion of this person's "
        "Tier I benefits for the income year. Include it in gross railroad_benefits "
        "as well. Illinois counts gross benefits once under 320 ILCS 25/3.07. "
        "This entry only helps estimate taxable benefits in a dependent's reported "
        "AGI under 26 USC 86. Leave blank (-1) to estimate from Social Security alone."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s86/",
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.07",
    )
