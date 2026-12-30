from policyengine_us.model_api import *


class ok_ccs_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the family is already enrolled in the Oklahoma Child Care Subsidy"
    documentation = (
        "Enter true for a family that is renewing, and false for a family "
        "that is applying. It defaults to false, so from February 2027 a "
        "family that applies gets the lower limit for new families, unless "
        "a month recorded 12 months after an approval counts as a renewal "
        "as described below. "
        "Enter each application or renewal month in ok_ccs_certified_assets. "
        "In the later months of an approval, the family stays eligible up to "
        "the Appendix C-4 limit, 85% of the state median income (45 CFR "
        "98.21(a)(1)), if it passed every test in the month it applied or "
        "renewed. If it did not, the family is a new applicant in the months "
        "that follow. "
        "A month recorded exactly 12 months after such an approval counts as a "
        "renewal if the family has no entry in that month (OAC 340:40-9-1(b)) "
        "and the family's income was never over the Appendix C-4 limit between "
        "the two. If the family left the program and applies again in that "
        "month, enter false for it, which counts from that month on. False "
        "entered for the family in a month between the two also means that it "
        "left, whatever other families enter. So does false entered for the "
        "whole year of the approval, even if the family was new then, unless "
        "the approval was in December. If such a family renews, enter true in "
        "the month it renews. "
        "A month recorded 12 months after an approval is no renewal either if no "
        "income counted at the approval for a child in or adopted from foster "
        "care and that has ended, for example because an adopted child turned "
        "6. Then the family needs a new application, unless another child has "
        "had care on the family's income since the approval (OAC "
        "340:40-3-1(a)(1)(D)). Another child counts only if it has days in "
        "childcare_attending_days_per_month for both months and no such "
        "exemption in either. If the state approved its care on the family's "
        "income only after the approval, enter true in the renewal month. "
        "The case of an adopted child who turned 6 stays "
        "open until the end of the month after the renewal month (OAC "
        "340:40-9-2(f)(3)(D)). Keep ok_ccs_financial_exemption entered until "
        "then. Do not record the renewal month, only the month of the new "
        "application. "
        "In every other case, enter true if the family is still enrolled: if it "
        "renewed and no month is recorded, if it renews in another month, or if "
        "its case was closed over the limit and reopened within 30 days (OAC "
        "340:40-9-2(g)). "
        "A family that closed its case itself and comes back within the 12 "
        "months is reopened (OAC 340:40-9-2(g)). Do not record that month. "
        "The model reads this input in the month of an application or renewal, "
        "and in a month with no application or renewal recorded in the last 12. "
        "An entry for one family does not count as an entry for another. "
        "But in a month with an entry, the model stores false from then on "
        "for families without one. If a family's renewal is not recorded "
        "12 months after an approval, enter true again for it in each such "
        "month while it is still enrolled. Enter false after a refusal, and "
        "after two months in a row over the Appendix C-4 limit."
    )
    defined_for = StateCode.OK
    reference = (
        "https://oklahoma.gov/okdhs/newsroom/2026/september/comm252026.html",
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(a)(1)",
        # OAC 340:40-3-1, 340:40-9-1 and 340:40-9-2, as amended effective 9-15-26
        "https://prod-ok-administrativerules.tecuity.com/api/BlobStorageGetFile?storageContainer=TitleHtml&name=Title_340.html",
    )
