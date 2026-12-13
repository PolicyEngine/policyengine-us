from policyengine_us.model_api import *


class ar_ui_base_period_wages(Variable):
    """Wages paid for Arkansas insured work in the four-quarter base period.

    PolicyEngine cannot derive quarterly UI wages from annual data, so this is
    a direct input. It defaults to zero and must be supplied by a household
    calculator or reform.
    """

    value_type = float
    entity = Person
    label = "Arkansas UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.AR
    reference = (
        "https://getpocketlaw.com/law/state_arkansas/section-11-10-201-base-period_b5bb76e49563",
        "https://getpocketlaw.com/law/state_arkansas/section-11-10-215-wages_2ea758e4f006",
    )
