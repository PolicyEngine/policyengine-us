from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    annual_charge_cents,
)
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
        "Florida pays the scheduled rate less one family copay. The family "
        "receives credit only for regular charges up to the scheduled rates, "
        "less that copay. With a positive unit bill, compare totals if any "
        "eligible child in care lacks a charge, otherwise compare totals by "
        "provider type. Without a unit bill compare each child separately. "
        "A reported zero is a charge of zero. With no bills, the entire "
        "payment stays with the provider. Before pooling incomplete charges, "
        "subtract positive reported charges for people outside the program "
        "or without care days, unless those charges exceed the unit bill."
    )
    reference = (
        "https://flrules.org/gateway/RuleNo.asp?ID=6M-4.400",
        # Form DEL-SR 20, sections 44-45. PDF pages 12-13
        "https://flrules.org/gateway/readRefFile.asp?refId=15178&filename=Form%20DEL-SR%2020.pdf#page=12",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        payment = spm_unit("fl_sr", period)
        if not np.any(payment):
            return payment
        # A person's charge is yearly, so the monthly period reads a twelfth.
        charge = person("pre_subsidy_childcare_expenses", period)
        attending = person("is_fl_sr_child_eligible", period) & (
            person("childcare_attending_days_per_month", year) > 0
        )
        charge = max_(charge, 0)
        attending_charge = where(attending, charge, 0)
        scheduled = fl_sr_scheduled_reimbursement(spm_unit, period)
        covered = spm_unit.sum(min_(attending_charge, scheduled))
        unit_bill = annual_charge_cents(
            spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        )
        if np.any(unit_bill > 0):
            reported = reports_childcare_charge(person, year)
            missing = spm_unit.any(attending & ~reported)
            annual = annual_charge_cents(person("pre_subsidy_childcare_expenses", year))
            other = spm_unit.sum(where(reported & ~attending, annual, 0))
            available = where(unit_bill >= other, unit_bill - other, unit_bill)
            available = available / (100 * MONTHS_IN_YEAR)
            # A unit total with complete charges identifies provider types,
            # but cannot distinguish providers within one type.
            provider = person("fl_sr_provider_type", period)
            by_type = sum(
                min_(
                    spm_unit.sum(where(provider == kind, attending_charge, 0)),
                    spm_unit.sum(where(provider == kind, scheduled, 0)),
                )
                for kind in provider.possible_values
            )
            pooled = min_(available, spm_unit.sum(scheduled))
            covered = where(unit_bill > 0, where(missing, pooled, by_type), covered)
        copay = spm_unit("fl_sr_copay", period)
        paid_on_bill = max_(covered - copay, 0)
        return max_(payment - paid_on_bill, 0)
