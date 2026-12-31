from policyengine_us.model_api import *


class co_ccap_child_has_qualified_noncitizen_status(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Child has another qualified noncitizen status for Colorado CCAP"
    documentation = (
        "Report a child who meets the federal qualified noncitizen requirements "
        "on a basis outside the immigration_status categories, such as the "
        "battered-child provisions of 8 U.S.C. § 1641(c)."
    )
    reference = (
        # 63 Fed. Reg. 41658 and 41660, PDF pages 279 and 281
        "https://www.govinfo.gov/content/pkg/FR-1998-08-04/pdf/FR-1998-08-04.pdf#page=279",
    )
