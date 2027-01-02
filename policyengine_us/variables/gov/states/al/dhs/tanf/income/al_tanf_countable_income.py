from policyengine_us.model_api import *


class al_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alabama TANF countable income"
    definition_period = MONTH
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=37"
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["al_tanf_countable_earned_income", "tanf_gross_unearned_income"],
        )

    def formula_2021(spm_unit, period, parameters):
        # Alabama DHR Public Assistance Payment Manual §§3225 and 3230(G)(5)
        # https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=45
        gov = parameters(period).gov
        threshold = gov.states.al.dhs.tanf.income.unearned_income_threshold
        person = spm_unit.members
        annual = np.zeros(person.count, dtype=np.float64)
        received = np.zeros(person.count, dtype=np.float64)
        # Under Ala. Admin. Code r. 660-2-2-.30(1), only available gross
        # income counts. Apply the exclusion per person and annual source.
        for source in gov.hhs.tanf.cash.income.sources.unearned:
            amount = max_(_restore_cents(person(source, period.this_year)), 0)
            annual += where(amount < threshold * MONTHS_IN_YEAR, 0, amount)
            received += amount

        monthly = annual / MONTHS_IN_YEAR
        gross = "tanf_gross_unearned_income"
        entered = [
            month
            for month in period.this_year.get_subperiods(MONTH)
            if has_input_for_period(person.simulation, gross, month)
        ]
        if entered:
            # §3225(E) counts interest when posted. Core fills people without an
            # entry with zero, so a zero alone doesn't say that a month had no
            # income. It does if the person's own months add up to their sources
            # for the year. Twelve amounts rounded to the cent can miss that sum
            # by six cents. An unitemized total cannot be split by source.
            posted = np.zeros(person.count, dtype=np.float64)
            for month in entered:
                posted += max_(_restore_cents(person(gross, month)), 0)
            complete = (posted > 0) & (np.abs(posted - received) < 0.065)
            monthly = where(complete, 0, monthly)
            if period in entered:
                supplied = _restore_cents(person(gross, period))
                # A positive total below $1 cannot include a $1 source.
                # Keep the actual receipt in posted even when excluded.
                countable = where(supplied < threshold, 0, supplied)
                monthly = where(supplied != 0, countable, monthly)

        earned = spm_unit("al_tanf_countable_earned_income", period)
        return earned.astype(np.float64) + spm_unit.sum(monthly)


def _restore_cents(stored):
    """Remove float32 storage noise only when whole cents round-trip."""
    amount = stored.astype(np.float64)
    cents = np.rint(amount * 100) / 100
    return where(cents.astype(stored.dtype) == stored, cents, amount)
