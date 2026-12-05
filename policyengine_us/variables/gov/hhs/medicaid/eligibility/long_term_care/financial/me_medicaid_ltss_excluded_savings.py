from policyengine_us.model_api import *


class me_medicaid_ltss_excluded_savings(Variable):
    value_type = float
    entity = Person
    label = "Maine Medicaid LTSS excluded savings amount"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = "Eligible savings held by a Maine institutional applicant qualifying for the up-to-$8,000 individual / $12,000 married-couple savings exclusion under 10-144 C.M.R. ch. 332, Part 16 § 4.47 and 2026 MaineCare Eligibility Guidelines p. 5 (applied after CSRA attribution per § 14-4.3(III)). Resets to 0 in unspecified months."
    reference = (
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-16-4"
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
