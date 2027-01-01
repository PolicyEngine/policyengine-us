from policyengine_us.model_api import *


class ca_infant_supplement_plan_children(Variable):
    value_type = float
    quantity_type = STOCK
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    label = "Number of children covered by a California infant supplement plan"
    documentation = (
        "On the parent, count paid children covered by a completed shared "
        "responsibility plan filed with the county, including continuing "
        "Kin-GAP plans. In supervised independent living, count children "
        "only after county approval of the parenting support plan and "
        "verification of the responsible adult. If these are complete only "
        "partway through a month, enter the covered share of that month, such "
        "as 0.5 from June 16, and the whole count from the next month, because "
        "an entry also holds for later months. In shared custody, report "
        "that approved plan even when the other parent receives the base. "
        "The model limits plans to bases paid to this parent if a parent "
        "receiving a base in the household has a residential placement or "
        "reports more children than the parent IDs identify."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11465.",
        # Question 27: the first month's increase is prorated.
        "https://cdss.ca.gov/lettersnotices/EntRes/getinfo/acl/2016/16-50.pdf#page=8",
    )
