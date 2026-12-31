from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.payment_standards import ga_dca_schedules


def highest_published_rate(household, period, parameters, months_back=0):
    """The home's highest DCA rate in force this month or in the past `months_back` months."""
    year = period.this_year
    month = np.datetime64(period.start.date, "M").astype(int)
    starts = [start for start in ga_dca_schedules if start <= month]
    # The schedules hold codes as text, and entered codes can be numbers.
    locations = pd.MultiIndex.from_arrays(
        [
            np.asarray(household("county_fips", year)).astype(str),
            np.asarray(household("zip_code", year)).astype(str),
        ]
    )
    is_sro = household("is_sro", year)
    bedrooms = where(is_sro, 0, household("bedrooms", year))
    # DCA's smallest voucher has one bedroom, so a studio gets the lower of the
    # rates for zero and one bedroom (24 CFR 982.505(c)(1)).
    studio = (bedrooms == 0) & ~is_sro
    highest = np.zeros(len(bedrooms))
    for start, replaced in zip(starts, starts[1:] + [month + 1]):
        if replaced > month - months_back:
            rates = ga_dca_schedules[start].reindex(locations).fillna(0).to_numpy()
            # Published schedules end at seven bedrooms. The 2024 one ends at six.
            column = np.clip(bedrooms, 0, rates.shape[1] - 1)
            rate = rates[np.arange(len(column)), column]
            rate = where(studio, min_(rate, rates[:, 1]), rate)
            highest = max_(highest, rate)
    sro_share = parameters(period).gov.hud.fmr.sro_share_of_zero_bedroom
    return where(is_sro, highest * sro_share, highest)


class ga_dca_payment_standard(Variable):
    value_type = float
    entity = Household
    definition_period = MONTH
    label = "Georgia DCA Housing Choice Voucher payment standard"
    documentation = (
        "The rate in DCA's current schedule for the home's size, ZIP code and county. "
        "A studio gets the one-bedroom rate if that is lower."
    )
    unit = USD
    defined_for = StateCode.GA
    reference = (
        "https://dca.georgia.gov/housing-choice-voucher/participants/participant-info-documents-downloads",
        "https://dca.georgia.gov/housing-choice-voucher/housing-choice-voucher/portability",
        # A single room uses 75 percent of the zero-bedroom standard.
        "https://www.law.cornell.edu/cfr/text/24/982.604#a",
        # The lower of the voucher's rate and the home's applies.
        "https://www.law.cornell.edu/cfr/text/24/982.505#c_1",
        # DCA's smallest voucher has one bedroom.
        "https://dca.georgia.gov/document/plans/2025-admin-plan/download#page=146",
    )

    def formula(household, period, parameters):
        return highest_published_rate(household, period, parameters)
