from policyengine_us.model_api import *


class childcare_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child care expenses"
    definition_period = YEAR
    unit = USD
    reference = (
        # PDF pages 13 and 17
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13",
        # PDF pages 1, 2 and 10 (invoice guidance and separate tuition example)
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=10",
    )

    def formula(spm_unit, period, parameters):
        pre_subsidy_childcare_expenses = add(
            spm_unit, period, ["pre_subsidy_childcare_expenses"]
        )
        subsidies = spm_unit("child_care_subsidies", period)
        # A payment above one provider's bill stays with that provider and
        # pays none of another provider's bill.
        above_bills = spm_unit("child_care_subsidies_above_provider_bills", period)
        return max_(pre_subsidy_childcare_expenses - (subsidies - above_bills), 0)
