from policyengine_us.model_api import *


class ga_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Georgia TANF assistance unit size"
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/_attachments/cover-letter-mt-72.pdf#page=1",
        # O.C.G.A. 1-2-1(d), as amended by 2019 House Bill 481: an unborn
        # child is included in population based determinations.
        "https://www.legis.ga.gov/api/legislation/document/20192020/187013#page=3",
    )
    defined_for = StateCode.GA

    # Section 1205: the unit is its members and the unborn children counted
    # in it.
    adds = [
        "ga_tanf_is_assistance_unit_member",
        "ga_tanf_unborn_children_in_unit",
    ]
