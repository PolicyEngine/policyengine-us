from policyengine_us.model_api import *


class MedicaidCommunityEngagementReview(Enum):
    NONE = "No application or renewal"
    APPLICATION = "New application"
    RENEWAL = "Renewal"


class medicaid_community_engagement_review(Variable):
    value_type = Enum
    entity = Person
    label = "Medicaid application or renewal for community engagement enforcement"
    definition_period = MONTH
    possible_values = MedicaidCommunityEngagementReview
    default_value = MedicaidCommunityEngagementReview.NONE
    documentation = (
        "Enter a new application in its submission month, except in IL in 2027. "
        "Enter a Nebraska renewal in the month the coverage period ends or a "
        "Montana renewal in the month the renewal is initiated. This input "
        "identifies the individuals whose 2026 eligibility is reviewed under "
        "the early rules. "
        "For 2027 renewals, enter the due month in CA, DE, LA, MI, NC, NJ, "
        "RI, VA, WI and WV. In all other states delaying enforcement except "
        "IL, enter the month the state initiates the renewal. In IL in 2027, "
        "enter an application or a renewal in the first month in which "
        "coverage could be denied or lost, October 2027 at the earliest. In "
        "WI, enter an early or late renewal submitted from July 1, 2027 as "
        "APPLICATION in its submission month."
    )
    reference = (
        "https://www.medicaid.gov/federal-policy-guidance/downloads/smd26006.pdf",
        "https://dhhs.ne.gov/Documents/MLTC-WR-Requirements-FAQ.pdf#page=2",
        "https://www.medicaid.gov/medicaid/spa/downloads/MT-26-0008.pdf#page=3",
        "https://hhs.iowa.gov/media/19817/download?inline=#page=1",
    )

    def formula_2027(person, period, parameters):
        # A review is a one-month event. Without a formula, Core can carry
        # an earlier application or renewal into an enforcement month.
        return person.filled_array(
            MedicaidCommunityEngagementReview.NONE.index, dtype=np.int8
        )
