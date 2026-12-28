from policyengine_us.model_api import *


class mt_tanf_us_entry_date(Variable):
    value_type = date
    entity = Person
    label = "U.S. entry date for Montana TANF"
    documentation = (
        "Actual U.S. entry date used for the August 22, 1996 cutoff and "
        "for a person who already had qualified status on entry."
    )
    definition_period = YEAR
    default_value = date.max
    reference = "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=161"
