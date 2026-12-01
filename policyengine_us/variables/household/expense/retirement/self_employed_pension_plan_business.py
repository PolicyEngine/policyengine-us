from policyengine_us.model_api import *


class SelfEmployedPensionPlanBusiness(Enum):
    SCHEDULE_C = "Schedule C business"
    SCHEDULE_F = "Schedule F farm"
    PARTNERSHIP = "Partnership"
    ALL = "All self-employment businesses"


class self_employed_pension_plan_business(Variable):
    value_type = Enum
    entity = Person
    possible_values = SelfEmployedPensionPlanBusiness
    default_value = SelfEmployedPensionPlanBusiness.ALL
    definition_period = YEAR
    label = "Business under which the self-employed retirement plan is established"
    documentation = (
        "The trade or business under which the person's SEP, SIMPLE or "
        "qualified plan (Schedule 1 line 16) is established: the Schedule C "
        "business, the Schedule F farm, or a partnership in which the person "
        "has Schedule K-1 box 14 code A net earnings. The plan deduction is "
        "limited to earned income from the plan's business. ALL (the default) "
        "means every one of these businesses with a net profit has a plan. "
        "The person's own businesses share section 415 limits. To apply "
        "separate limits to an independent partnership's plan, set "
        "self_employed_partnership_has_separate_pension_limits. Form 7206 "
        "line 9 uses the least deduction the plan under the health plan's "
        "business must carry, given the capacities of the other plans. "
        "A named business limits "
        "the deduction to that business's earned income, as when the person "
        "has more than one business but only one has a plan. The input "
        "cannot name two of the three businesses."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subpartD-partI-subpartA-sec404.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subpartD-partI-subpartA-sec401.htm",
        # PDF pages 7, 39: with more than one business but only one plan,
        # only that business's earned income counts; a sole proprietor is
        # their own employer, and a partnership is each partner's employer;
        # Deduction Worksheet step 1 takes Schedule C, Schedule F or K-1 box
        # 14 code A.
        "https://www.irs.gov/pub/irs-prior/p560--2025.pdf#page=7",
    )
