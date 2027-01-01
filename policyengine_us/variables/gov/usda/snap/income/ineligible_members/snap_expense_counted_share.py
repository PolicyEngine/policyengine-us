from policyengine_us.model_api import *


class snap_expense_counted_share(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP share of expenses without a named payer counted toward deductions"
    documentation = (
        "Bills that name no payer, such as a mortgage or child care, count at "
        "the shares of the members in share_of_spm_unit_bills_paid. The part "
        "that isn't entered is split evenly among people outside institutions. "
        "Without any entry, all of a bill counts if everyone at home who doesn't "
        "count in full is a child who can't be the payer, and only the eligible "
        "members' shares count in Texas if a prorated member has the only income."
    )
    definition_period = MONTH
    unit = "/1"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )

    def formula(spm_unit, period, parameters):
        # Each payer's per capita portion counts at that member's share:
        # ineligible students and excluded residents can make payments
        # outside the household's expenses (273.11(d)(1));
        # the portion paid by prorated members is divided evenly among
        # household members with all but the ineligible members' shares
        # counted (273.11(c)(2)(iii)); and expenses of members sanctioned
        # under 273.11(c)(1) continue to count in their entirety.
        # snap_counted_housing_cost counts rent and property tax by payer.
        person = spm_unit.members
        share = person("snap_payer_counted_share", period)
        resident = person("is_snap_institution_resident", period)
        size = spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(resident)
        # Subtract the uncounted portion of each member's per capita
        # payment rather than summing counted shares directly, so a
        # spm_unit_size exceeding the modeled member count leaves the
        # share at one.
        uncounted = spm_unit.sum((1 - share) * ~resident)
        even_split = max_(1 - uncounted / max_(size, 1), 0)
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
        return counted / max_(entered, 1)
