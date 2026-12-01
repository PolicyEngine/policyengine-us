from policyengine_us.model_api import *


class pre_subsidy_childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "Pre subsidy child care expenses"
    definition_period = YEAR
    unit = USD

    def formula(person, period, parameters):
        # Split the SPM unit's bill across its children.
        spm_unit = person.spm_unit
        childcare_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        bill_recipient = person("is_child", period)
        recipient_count = spm_unit.sum(bill_recipient)
        unallocated_vt_bill = (
            (recipient_count == 0)
            & (childcare_expenses != 0)
            & (person.household("state_code", period) == StateCode.VT)
        )
        if unallocated_vt_bill.any():
            # Vermont CCFAP can cover a child through age 18.
            eligible_child = person("vt_ccfap_eligible_child", period.first_month)
            bill_recipient = bill_recipient | (unallocated_vt_bill & eligible_child)
            recipient_count = spm_unit.sum(bill_recipient)
        return childcare_expenses / max_(recipient_count, 1) * bill_recipient
