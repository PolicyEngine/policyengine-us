from policyengine_us.model_api import *


class nd_tanf_excluded_child_support(Variable):
    value_type = float
    entity = Person
    label = "Child support excluded from North Dakota TANF income"
    documentation = "Monthly portion of child_support_received that was disbursed by a child support agency or assigned to the Child Support Division. Leave at zero for direct, unassigned support."
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=34",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm",
    )
    defined_for = StateCode.ND
