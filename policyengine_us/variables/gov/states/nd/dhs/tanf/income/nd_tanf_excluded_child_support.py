from policyengine_us.model_api import *


class nd_tanf_excluded_child_support(Variable):
    value_type = float
    entity = Person
    label = "Child support excluded from North Dakota TANF income"
    documentation = "Portion of the person’s monthly child support disbursed by an agency or assigned to the Child Support Division. Report for the same person and month as the receipt. Defaults to zero."
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=34",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm",
    )
    defined_for = StateCode.ND
