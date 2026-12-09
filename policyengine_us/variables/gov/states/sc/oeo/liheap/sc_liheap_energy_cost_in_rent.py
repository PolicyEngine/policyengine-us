from policyengine_us.model_api import *


class sc_liheap_energy_cost_in_rent(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Carolina LIHEAP home energy cost included in rent"
    documentation = (
        "The part of the household's rent that pays for home energy (heating, "
        "cooling and electricity), when the landlord bills the energy in the "
        "rent rather than separately. Annual amount."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = (
        # PDF pages 8,10
        "https://liheapch.acf.gov/docs/2027/state-plans/SC_Plan_2027.pdf#page=8",
        # PDF pages 296,337
        "https://oeo.sc.gov/managedsites/prd/oeo/documents/2026%20South%20Carolina%20LIHEAP%20Model%20Plan%20w%20Attachments.pdf#page=296",
    )
