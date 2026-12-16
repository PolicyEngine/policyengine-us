from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def tanf_can_be_paid(spm_unit, year, parameters):
    if parameters(year).gov.hhs.tanf.abolish_tanf:
        return spm_unit.filled_array(False)
    return spm_unit("takes_up_tanf_if_eligible", year)


def prior_award_restricts(spm_unit, period, parameters):
    prior_year = period.last_year
    if prior_year.start.year < FIRST_MODELED_YEAR:
        return spm_unit.filled_array(False)
    can_be_paid = tanf_can_be_paid(spm_unit, prior_year, parameters)
    if not can_be_paid.any():
        return can_be_paid
    prior_grant_month = spm_unit("tx_ottanf_grant_month", prior_year)
    return can_be_paid & (period.start.month < prior_grant_month)


def _monthly_offers(spm_unit, year):
    # Read the public offer before applying restrictions from an election.
    # The selector accounts for those restrictions after collecting offers.
    simulation = spm_unit.simulation
    name = "_tx_ottanf_offers"
    while name == simulation.branch_name or name in simulation.branches:
        name += "_"
    branch = simulation.get_branch(name)
    try:
        no_award = spm_unit.filled_array(0)
        branch.set_input("tx_ottanf_grant_month", year, no_award)
        if year.start.year > FIRST_MODELED_YEAR:
            branch.set_input("tx_ottanf_grant_month", year.last_year, no_award)
        return np.stack(
            [
                branch.calculate("tx_ottanf", month)
                for month in year.get_subperiods(MONTH)
            ]
        )
    finally:
        simulation.branches.pop(name)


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
        offers = _monthly_offers(spm_unit, period)
        grant_month = spm_unit.filled_array(0)
        if not offers.any():
            return grant_month

        # A January grant cannot restrict benefits in the following year.
        # Look back until no earlier grant can affect the next year's choice.
        options_by_year = [(period, offers)]
        prior_year = period.last_year
        while prior_year.start.year >= FIRST_MODELED_YEAR:
            can_be_paid = tanf_can_be_paid(spm_unit, prior_year, parameters)
            if not can_be_paid.any():
                break
            offers = _monthly_offers(spm_unit, prior_year) * can_be_paid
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
            regular = np.stack(
                [
                    spm_unit("tx_regular_tanf", month)
                    for month in year.get_subperiods(MONTH)
                ]
            )
            # Regular payments before the effective month are common to both options.
            from_grant_month = months >= first_offer + 1
            total_regular = np.sum(
                where(available & from_grant_month, regular, 0),
                axis=0,
                dtype=np.float64,
            )

            award_cents = np.rint(award.astype(np.float64) * 100)
            regular_cents = np.rint(total_regular * 100)
            elect_one_time = (award > 0) & (award_cents > regular_cents)
            grant_month = where(elect_one_time, first_offer + 1, 0)

        return grant_month
