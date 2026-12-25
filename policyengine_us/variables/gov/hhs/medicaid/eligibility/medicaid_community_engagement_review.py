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
        "Enter a new application in its submission month. Enter a Nebraska "
        "renewal in the month the coverage period ends or a Montana renewal "
        "in the month the renewal is initiated. This input identifies the "
        "individuals whose 2026 eligibility is reviewed under the early rules. "
        "For 2027 renewals, enter the due month in CA, DE, LA, MI, NC, NJ, "
        "RI, VA, WI and WV, or the first month of potential coverage loss "
        "in IL. In all other states delaying enforcement, enter the month "
        "the state initiates the renewal."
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
