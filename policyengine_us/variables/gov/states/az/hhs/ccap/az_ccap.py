from policyengine_us.model_api import *


class az_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Arizona Child Care Assistance Program benefit"
    definition_period = MONTH
    defined_for = "az_ccap_eligible"
    reference = (
        "https://des.az.gov/sites/default/files/dl/CCA-1227A.pdf",
        # R6-5-4925 and Appendix B, PDF pages 41 and 44.
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=41",
    )

    def formula(spm_unit, period):
        person = spm_unit.members
        assisted_child = person("az_ccap_assisted_child", period)
        reimbursement = person("az_ccap_max_reimbursement", period)
        max_reimbursement = spm_unit.sum(where(assisted_child, reimbursement, 0))
        year = period.this_year
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        invoices = person("pre_subsidy_childcare_expenses", year)
        if has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        ):
            # Omitted invoices default to -0.0. An explicit zero means free care.
            omitted = (invoices == 0) & np.signbit(invoices)
            unpriced = omitted & person("shares_childcare_bill", year)
            invoices = max_(invoices, 0)
            remainder = max_(bill - spm_unit.sum(invoices), 0)
            share = remainder / max_(spm_unit.sum(unpriced), 1)
            invoices = where(unpriced, spm_unit.project(share), invoices)
        # Without itemization the person variable already divides the family bill.
        authorized = spm_unit.sum(
            where(assisted_child & (reimbursement > 0), invoices, 0)
        )
        if has_input_for_period(
            person.simulation, "spm_unit_pre_subsidy_childcare_expenses", year
        ):
            authorized = min_(authorized, bill)
        authorized_expenses = authorized / MONTHS_IN_YEAR
        copay = spm_unit("az_ccap_copay", period)
        return max_(min_(authorized_expenses, max_reimbursement) - copay, 0)
