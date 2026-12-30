from policyengine_us.model_api import *


class nc_sa_in_home_adjusted_payment(Variable):
    value_type = float
    entity = Person
    label = (
        "North Carolina SA adjusted monthly in-home payment approved by a case manager"
    )
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NC
    documentation = (
        "Enter the lower payment authorized after the local economic assessment "
        "before January 2023. Zero means the full standard payment applies."
    )
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/SessionLaws/HTML/2011-2012/SL2012-142.html",
        "https://policies.ncdhhs.gov/wp-content/uploads/daas-18-02-sa-ih-cola-2018.pdf#page=2",
        "https://policies.ncdhhs.gov/wp-content/uploads/SAIH-CM-MANUAL-CHANGE-NOTICE-3_17_23-1.pdf#page=1",
    )
