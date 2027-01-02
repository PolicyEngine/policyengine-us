from policyengine_us.model_api import *


class federal_adoption_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal adoption credit claimed"
    documentation = (
        "The adoption credit claimed on the federal return (Form 8839), with "
        "the refundable and nonrefundable parts together. Include a credit "
        "carried forward from an earlier year only in the year it is claimed. "
        "PolicyEngine does not compute the federal adoption credit. This input "
        "does not lower federal income tax; it only carries the claimed amount "
        "to state credits based on it."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section23&num=0&edition=prelim"
