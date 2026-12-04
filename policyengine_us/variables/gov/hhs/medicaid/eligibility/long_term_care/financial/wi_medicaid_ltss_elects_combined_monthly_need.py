from policyengine_us.model_api import *


class wi_medicaid_ltss_elects_combined_monthly_need(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Wisconsin dual-institutional couple elects combined Monthly Need test"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when both spouses in a Wisconsin marital unit are "
        "institutionalized (in the same facility or separate facilities) and "
        "consent to the optional combined ILTC Monthly Need test under "
        "Wisconsin Medicaid Eligibility Handbook §§ 27.5.2 and 27.6.3. When "
        "True and both spouses are in institutional medically needy "
        "evaluation, both spouses pass income eligibility if combined gross "
        "countable monthly income is strictly below combined Monthly Need. A "
        "monthly formula resets this flag to False in unspecified months."
    )
    reference = (
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/27/27.5.htm",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/27/27.6.htm",
    )

    def formula(marital_unit, period, parameters):
        return False
