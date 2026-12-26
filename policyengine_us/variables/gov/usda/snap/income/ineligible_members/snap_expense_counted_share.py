from policyengine_us.model_api import *


class snap_expense_counted_share(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP share of expenses counted toward deductions"
    definition_period = MONTH
    unit = "/1"
    documentation = (
        "Share of the shelter and dependent care costs entered for the whole "
        "SPM unit that counts toward SNAP deductions. Costs entered for the "
        "person who pays them count in snap_countable_housing_cost."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )

    def formula(spm_unit, period, parameters):
        # Shared expenses are assumed to be paid evenly by the members marked
        # as their payers, or evenly per capita if no one is marked, and
        # each payer's portion counts at that member's income
        # counted share: ineligible students are nonhousehold members
        # whose payments are not the household's expense (273.11(d)(1));
        # the portion paid by prorated members is divided evenly among
        # household members with all but the ineligible members' shares
        # counted (273.11(c)(2)(iii)); and expenses of members sanctioned
        # under 273.11(c)(1) continue to count in their entirety.
        person = spm_unit.members
        share = person("snap_income_counted_share", period)
        size = spm_unit("spm_unit_size", period.this_year)
        # Subtract the uncounted portion of each member's per capita
        # payment rather than summing counted shares directly, so a
        # spm_unit_size exceeding the modeled member count leaves the
        # share at one.
        per_capita = max_(1 - spm_unit.sum(1 - share) / max_(size, 1), 0)
        payer = person("pays_shelter_and_care_costs", period.this_year)
        payers = spm_unit.sum(payer)
        by_payer = 1 - spm_unit.sum((1 - share) * payer) / max_(payers, 1)
        uses_payers = (payers > 0) & spm_unit("snap_expense_payers_matter", period)
        return where(uses_payers, by_payer, per_capita)
