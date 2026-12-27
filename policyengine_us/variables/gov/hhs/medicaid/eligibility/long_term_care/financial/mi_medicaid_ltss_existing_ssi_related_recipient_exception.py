from policyengine_us.model_api import *


class mi_medicaid_ltss_existing_ssi_related_recipient_exception(Variable):
    value_type = bool
    entity = Person
    label = "Michigan BEM 402 existing SSI-related Medicaid recipient asset exception"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Michigan applicant entering LTC/hospital care with a "
        "community spouse is already eligible for and receiving Michigan "
        "SSI-related Medicaid and either (a) the prior SSI-related asset "
        "group included the community spouse or (b) the community spouse is "
        "receiving Michigan SSI-related Medicaid/SSI (MDHHS BEM 402 p. 2 "
        "Special Exception Policy). Under this exception, no Initial Asset "
        "Assessment or CSRA is computed; the client is automatically "
        "asset-eligible at initial eligibility and enters the 12-month "
        "presumed asset eligible period. A monthly formula resets this flag "
        "to False in unspecified months."
    )
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/402.pdf#page=2"
    )

    def formula(person, period, parameters):
        return False
