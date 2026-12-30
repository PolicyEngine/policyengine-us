from policyengine_us.model_api import *


class al_ssp_disqualified_care_provider(Variable):
    value_type = bool
    entity = Person
    label = "Alabama SSP home care provider fails qualification rules"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = (
        "https://admincode.alaleg.gov/api/chapter/660-2-4#page=19",
        "https://admincode.alaleg.gov/api/chapter/660-2-4#page=20",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=102",
    )
    documentation = (
        "Enter true if the home care provider is a prohibited relative or "
        "fails the provider requirements. The provider must work for a "
        "certified home health agency unless services are unavailable "
        "in the county or to the individual and the provider meets DHR's "
        "requirements. Omission "
        "assumes a qualified provider."
    )
