from policyengine_us.model_api import *


class snap_expense_counted_share(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP share of expenses without a named payer counted toward deductions"
    documentation = (
        "Bills that name no payer, such as a mortgage or child care, are "
        "assumed to be paid evenly per capita. Prorated members are assumed "
        "to pay nothing if none of them has income, somebody who counts in "
        "full does, and an adult who counts in full lives there. A member's "
        "income is their own earnings and unearned income. Cash assistance "
        "for the whole unit is not the prorated members' income."
    )
    definition_period = MONTH
    unit = "/1"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )

    def formula(spm_unit, period, parameters):
        # Each payer's per capita portion counts at that member's share:
        # ineligible students are nonhousehold members whose payments
        # are not the household's expense (273.11(d)(1));
        # the portion paid by prorated members is divided evenly among
        # household members with all but the ineligible members' shares
        # counted (273.11(c)(2)(iii)); and expenses of members sanctioned
        # under 273.11(c)(1) continue to count in their entirety.
        # snap_counted_housing_cost counts rent and property tax by payer.
        person = spm_unit.members
        share = person("snap_payer_counted_share", period)
        size = spm_unit("spm_unit_size", period.this_year)
        # The entries don't show who pays a bill that names no payer. Prorated
        # members without income are assumed to pay none of it if an adult who
        # counts in full can pay from their own income, another such member's
        # or cash assistance for the unit.
        prorated = person("is_snap_prorated_income_member", period)
        full_count = person("snap_income_counted_share", period) == 1
        has_income = person("snap_own_income_person", period) > 0
        p = parameters(period).gov.usda.snap.income.sources
        unit_aid = add(spm_unit, period, p.unearned_spm_unit) > 0
        adult = person("is_adult", period.this_year)
        others_pay = (
            ~spm_unit.any(prorated & has_income)
            & (spm_unit.any(full_count & has_income) | unit_aid)
            & spm_unit.any(full_count & adult)
        )
        # Subtract the uncounted portion of each member's per capita
        # payment rather than summing counted shares directly, so a
        # spm_unit_size exceeding the modeled member count leaves the
        # share at one.
        pays = ~(prorated & spm_unit.project(others_pay))
        return max_(1 - spm_unit.sum((1 - share) * pays) / max_(size, 1), 0)
