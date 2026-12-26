from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.doe.sr.fl_sr import (
    fl_sr_scheduled_reimbursement,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


class fl_sr_payment_above_bill(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    label = "Florida School Readiness payment above the family's bill"
    documentation = (
        "The part of the state's payment that goes to the provider above what "
        "the family is billed for its eligible children. Florida pays the "
        "scheduled rate less the family copay, whatever the bill is, so the "
        "family still owes its copay on a smaller bill. A child entered with a "
        "charge of 0 is billed nothing. Once the family enters a charge for "
        "anyone, an eligible child without one counts as billed nothing. "
        "Otherwise, children under 18 with care days share the unit bill "
        "equally. With no bill entered, this is zero."
    )
    reference = (
        "https://flrules.org/gateway/RuleNo.asp?ID=6M-4.400",
        # Form DEL-SR 20, sections 44-45. PDF pages 12-13
        "https://flrules.org/gateway/readRefFile.asp?refId=15178&filename=Form%20DEL-SR%2020.pdf#page=12",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        # A person's charge is yearly, so the monthly period reads a twelfth.
        charge = person("pre_subsidy_childcare_expenses", period)
        is_eligible_child = person("is_fl_sr_child_eligible", period)
        bill = max_(spm_unit.sum(where(is_eligible_child, charge, 0)), 0)
        reports_charge = reports_childcare_charge(person, year)
        knows_bill = spm_unit.any((charge > 0) | (is_eligible_child & reports_charge))
        # Read the unit bill directly, even when another unit itemizes.
        itemized = spm_unit.any(reports_charge)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        attending = person("is_child", year) & (
            person("childcare_attending_days_per_month", year) > 0
        )
        eligible_share = spm_unit.sum(attending & is_eligible_child) / max_(
            spm_unit.sum(attending), 1
        )
        bill = where(itemized, bill, unit_bill * eligible_share)
        knows_bill = where(itemized, knows_bill, unit_bill > 0)
        scheduled = fl_sr_scheduled_reimbursement(spm_unit, period)
        copay = spm_unit("fl_sr_copay", period)
        paid_on_bill = max_(min_(bill, scheduled) - copay, 0)
        payment = spm_unit("fl_sr", period)
        return knows_bill * max_(payment - paid_on_bill, 0)
