from policyengine_us.model_api import *


class snap_expense_counted_share(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP share of expenses without a named payer counted toward deductions"
    documentation = (
        "Bills that name no payer, such as a mortgage or child care, count at "
        "the shares of the members in share_of_spm_unit_bills_paid. The part "
        "that isn't entered for anyone is assumed to be paid evenly per capita. "
        "What an ineligible student pays doesn't count. "
        "Without any entry, all of a bill counts if every member who doesn't "
        "count in full is a child who can't be the payer, and only the eligible "
        "members' shares count in Texas if a prorated member has the only income. "
        "All bills are split evenly if snap_calculated_tanf_splits_bills_evenly is "
        "true."
    )
    definition_period = MONTH
    unit = "/1"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )

    def formula(spm_unit, period, parameters):
        # snap_counted_housing_cost counts rent and property tax by payer.
        person = spm_unit.members
        # An ineligible student isn't a household member, so what the student
        # pays, from income or from savings, isn't the household's expense
        # (273.11(d)(1)).
        student = person("is_snap_ineligible_student", period)
        share = person("snap_payer_counted_share", period) * ~student
        even_split = spm_unit("snap_evenly_split_bill_share", period)
        paid = person("share_of_spm_unit_bills_paid", period.this_year)
        entered = spm_unit.sum(paid)
        payer_is_known = spm_unit("snap_shared_bill_payer_is_known", period)
        not_entered = select(
            [
                spm_unit("snap_prorated_members_pay_all_bills", period),
                # Only members who count in full can be the payers.
                payer_is_known & (entered == 0),
            ],
            [spm_unit("snap_prorated_income_fraction", period), 1],
            default=even_split,
        )
        counted = spm_unit.sum(paid * share) + max_(1 - entered, 0) * not_entered
        # Entries that add up to more than one are scaled down.
        by_payer = counted / max_(entered, 1)
        split_evenly = spm_unit("snap_calculated_tanf_splits_bills_evenly", period)
        return where(split_evenly, even_split, by_payer)
