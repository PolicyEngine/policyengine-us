from policyengine_us.model_api import *


class me_medicaid_ltss_excluded_income(Variable):
    value_type = float
    entity = Person
    label = "Maine Medicaid LTSS Part 17 excluded monthly income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly receipts included within a MaineCare institutional applicant's "
        "reported gross income that are excluded under 10-144 C.M.R. ch. 332 "
        "Part 17 (such as municipal General Assistance under § 4.26, if not "
        "already reported in medicaid_ltss_state_local_needs_based_assistance). "
        "Excluded prior to Maine's private-pay facility rate ceiling and "
        "medically needy deductible calculations. Defaults to zero."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-17-4",
    )

    def formula(person, period, parameters):
        return 0
