from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def _monthly_values(spm_unit, variable, year):
    return np.stack([spm_unit(variable, month) for month in year.get_subperiods(MONTH)])


class tx_ottanf_grant_month(Variable):
    value_type = int
    entity = SPMUnit
    label = "Month of the selected Texas One-Time TANF grant, or zero"
    definition_period = YEAR
    quantity_type = STOCK
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-2430-who-not-eligible#A2431.1",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-110-tanf#C112",
    )

    def formula(spm_unit, period, parameters):
        offers = _monthly_values(spm_unit, "tx_ottanf", period)
        grant_month = spm_unit.filled_array(0)
        if not offers.any():
            return grant_month

        # A January grant cannot restrict benefits in the following year.
        # Look back until no earlier grant can affect the next year's choice.
        options_by_year = [(period, offers)]
        prior_year = period.last_year
        while prior_year.start.year >= FIRST_MODELED_YEAR:
            offers = _monthly_values(spm_unit, "tx_ottanf", prior_year)
            took_up_tanf = spm_unit("takes_up_tanf_if_eligible", prior_year)
            offers = offers * took_up_tanf
            if not offers[1:].any():
                break
            options_by_year.append((prior_year, offers))
            prior_year = prior_year.last_year

        months = np.arange(1, MONTHS_IN_YEAR + 1)[:, None]
        for year, offers in reversed(options_by_year):
            # A prior grant restricts months before its anniversary.
            available = months >= grant_month
            offers = where(available, offers, 0)
            first_offer = np.argmax(offers > 0, axis=0)
            award = np.take_along_axis(offers, first_offer[None, :], axis=0)[0]
            regular = _monthly_values(spm_unit, "tx_regular_tanf", year)
            total_regular = np.sum(
                where(available, regular, 0), axis=0, dtype=np.float64
            )

            award_cents = np.rint(award.astype(np.float64) * 100)
            regular_cents = np.rint(total_regular * 100)
            elect_one_time = (award > 0) & (award_cents > regular_cents)
            grant_month = where(elect_one_time, first_offer + 1, 0)

        return grant_month
