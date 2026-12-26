from policyengine_us.model_api import *


class snap_expense_counted_share(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP share of expenses without a named payer counted toward deductions"
    definition_period = MONTH
    unit = "/1"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )

    def formula(spm_unit, period, parameters):
        # Expenses that name no payer, such as a mortgage or child care,
        # are assumed to be paid evenly per capita, and
        # each payer's per capita portion counts at that member's income
        # counted share: ineligible students are nonhousehold members
        # whose payments are not the household's expense (273.11(d)(1));
        # the portion paid by prorated members is divided evenly among
        # household members with all but the ineligible members' shares
        # counted (273.11(c)(2)(iii)); and expenses of members sanctioned
        # under 273.11(c)(1) continue to count in their entirety.
        # snap_counted_housing_cost counts rent and property tax by payer.
        person = spm_unit.members
        share = person("snap_income_counted_share", period)
        size = spm_unit("spm_unit_size", period.this_year)
        # Prorated members are assumed to pay no larger part of a bill
        # than their part of the unit's income if an adult who counts in
        # full could pay it. So they pay none of it without income.
        prorated = person("is_snap_prorated_income_member", period)
        p = parameters(period).gov.usda.snap.income.sources
        income = max_(
            add(
                person,
                period,
                [
                    "snap_earned_income_person",
                    "snap_gross_self_employment_income_person",
                    "snap_unearned_income_person",
                ],
            ),
            0,
        )
        unit_income = spm_unit.sum(income) + add(spm_unit, period, p.unearned_spm_unit)
        income_part = spm_unit.sum(income * prorated) / where(
            unit_income > 0, unit_income, 1
        )
        per_capita_part = spm_unit.sum(prorated) / max_(size, 1)
        other_adult = spm_unit.any(person("is_adult", period.this_year) & (share == 1))
        limited = other_adult & (unit_income > 0) & (income_part < per_capita_part)
        paid = where(limited, income_part / where(limited, per_capita_part, 1), 1)
        # Subtract the uncounted portion of each member's per capita
        # payment rather than summing counted shares directly, so a
        # spm_unit_size exceeding the modeled member count leaves the
        # share at one.
        uncounted = spm_unit.sum(
            (1 - share) * where(prorated, spm_unit.project(paid), 1)
        )
        return max_(1 - uncounted / max_(size, 1), 0)
