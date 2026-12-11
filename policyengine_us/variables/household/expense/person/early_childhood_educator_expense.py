from policyengine_us.model_api import *


class early_childhood_educator_expense(Variable):
    value_type = float
    entity = Person
    label = "Early childhood educator expenses"
    unit = USD
    documentation = (
        "The part of educator_expense that the person paid or incurred as an "
        "early childhood educator rather than as a kindergarten through grade "
        "12 educator. Enter it as part of educator_expense too; this input "
        "only identifies the early childhood share, which some states add "
        "back. Defaults to zero."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/62#d_1",
        # Pub. L. 119-111, division B, section 1 (140 Stat. 1049).
        "https://www.govinfo.gov/content/pkg/PLAW-119publ111/html/PLAW-119publ111.htm",
    )
