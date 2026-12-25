from policyengine_us.model_api import *


class ok_ccs_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the family is already enrolled in the Oklahoma Child Care Subsidy"
    documentation = (
        "Enter true for a family that is renewing, and false for a family "
        "that is applying. It defaults to false, so from February 2027 a "
        "family that applies gets the lower limit for new families. The model "
        "reads this in the month of an application or renewal, and in a month "
        "with no application or renewal recorded in ok_ccs_certified_assets in "
        "the last 12. "
        "In the later months of an approval, the family stays eligible up to "
        "the Appendix C-4 limit, 85% of the state median income (45 CFR "
        "98.21(a)(1)), if it passed every test in the month it applied or "
        "renewed. If it did not, the family is a new applicant in the months "
        "that follow. This input keeps its value until it is changed, also in "
        "later years, so enter false again after a refusal. Enter each "
        "application or renewal month in ok_ccs_certified_assets."
    )
    defined_for = StateCode.OK
    reference = (
        "https://oklahoma.gov/okdhs/newsroom/2026/september/comm252026.html",
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(a)(1)",
    )
