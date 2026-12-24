from policyengine_us.model_api import *


class ca_tanf_countable_income_applicant(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs Countable Income for Eligibility"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11450.12."

    def formula(spm_unit, period, parameters):
        months = period.get_subperiods(MONTH)
        # Amounts are stored in single precision. A month's countable earnings
        # times 12 is a whole number of cents, so this restores the exact amount,
        # including any fraction of a cent, for each worker whose pay is under about
        # $98,000 a year, well above every income limit.
        monthly_countable_by_person = [
            np.round(
                spm_unit.members(
                    "ca_tanf_earned_income_after_disregard_person", month
                ).astype(np.float64)
                * MONTHS_IN_YEAR,
                2,
            )
            / MONTHS_IN_YEAR
            for month in months
        ]
        countable_earned_from_people = spm_unit.sum(sum(monthly_countable_by_person))
        gross_earned = spm_unit("ca_tanf_earned_income", period)
        gross_earned_from_people = add(
            spm_unit, period, ["ca_tanf_earned_income_person"]
        )
        monthly_gross_earned = (
            np.round(gross_earned.astype(np.float64), 2) / period.size_in_months
        )
        legacy_countable_earned = sum(
            max_(
                monthly_gross_earned
                - parameters(
                    subperiod
                ).gov.states.ca.cdss.tanf.cash.income.disregards.applicant.flat,
                0,
            )
            for subperiod in months
        )
        # Preserve per-person disregards for modeled earnings, but keep direct
        # aggregate overrides usable in tests/debugging when person inputs are absent
        # or intentionally out of sync. The family's total is rounded to single
        # precision when it is stored, so the two can differ by a fraction of a
        # cent. Only a larger gap means that the total was entered directly.
        entered_directly = np.abs(gross_earned - gross_earned_from_people) > 1
        countable_earned = where(
            entered_directly,
            legacy_countable_earned,
            countable_earned_from_people,
        )
        db_unearned = spm_unit("ca_tanf_db_unearned_income", period)
        other_unearned = spm_unit("ca_tanf_other_unearned_income", period)

        total = (
            countable_earned
            + np.round(db_unearned.astype(np.float64), 2)
            + np.round(other_unearned.astype(np.float64), 2)
        )
        # Round once, on the family's total. Rounding down to the cent cannot move
        # a total across a limit in whole cents. The inner rounding only removes
        # float64 noise, which is far smaller than a twelfth of a cent.
        return np.floor(np.round(total * 100, 3)) / 100
