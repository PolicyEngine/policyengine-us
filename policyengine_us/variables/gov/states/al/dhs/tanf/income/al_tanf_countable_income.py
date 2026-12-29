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
        # https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=49
        gov = parameters(period).gov
        threshold = gov.states.al.dhs.tanf.income.unearned_income_threshold
        person = spm_unit.members
        annual = np.zeros(person.count, dtype=np.float64)
        # Under Ala. Admin. Code r. 660-2-2-.30(1), only available gross
        # income counts. Apply the exclusion per person and annual source.
        for source in gov.hhs.tanf.cash.income.sources.unearned:
            amount = max_(_restore_cents(person(source, period.this_year)), 0)
            annual += where(amount < threshold * MONTHS_IN_YEAR, 0, amount)

        monthly = annual / MONTHS_IN_YEAR
        gross = "tanf_gross_unearned_income"
        if has_input_for_period(person.simulation, gross, period):
            # §3225(E) counts interest when posted. Core fills missing people
            # with zero, so only this person's nonzero inputs establish a
            # monthly series. An unitemized total cannot be split by source.
            supplied = _restore_cents(person(gross, period))
            has_series = supplied != 0
            for month in period.this_year.get_subperiods(MONTH):
                if month != period and has_input_for_period(
                    person.simulation, gross, month
                ):
                    has_series |= person(gross, month) != 0
            monthly = where(has_series, max_(supplied, 0), monthly)

        earned = spm_unit("al_tanf_countable_earned_income", period)
        return earned.astype(np.float64) + spm_unit.sum(monthly)


def _restore_cents(stored):
    """Remove float32 storage noise only when whole cents round-trip."""
    amount = stored.astype(np.float64)
    cents = np.rint(amount * 100) / 100
    return where(cents.astype(stored.dtype) == stored, cents, amount)
