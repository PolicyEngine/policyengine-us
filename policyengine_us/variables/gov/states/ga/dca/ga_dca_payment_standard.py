from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.payment_standards import ga_dca_schedule


class ga_dca_payment_standard(Variable):
    value_type = float
    entity = Household
    definition_period = MONTH
    label = "Georgia DCA Housing Choice Voucher payment standard"
    unit = USD
    defined_for = StateCode.GA
    reference = (
        "https://dca.georgia.gov/housing-choice-voucher/participants/participant-info-documents-downloads",
        "https://dca.georgia.gov/housing-choice-voucher/housing-choice-voucher/portability",
        "https://www.law.cornell.edu/cfr/text/24/982.604",
    )

    def formula(household, period, parameters):
        schedule = ga_dca_schedule(str(period.start)[:7])
        if schedule is None:
            return 0
        year = period.this_year
        county = household("county_fips", year)
        zip_code = household("zip_code", year)
        sro = household("is_sro", year)
        bedrooms = where(sro, 0, household("bedrooms", year)).astype(int)
        locations = pd.MultiIndex.from_arrays([county, zip_code])
        rates = schedule.reindex(locations).fillna(0).to_numpy()
        # DCA's published lookup ends at seven bedrooms.
        size = np.clip(bedrooms, 0, rates.shape[1] - 1)
        standard = rates[np.arange(len(size)), size]
        sro_share = parameters(
            period
        ).gov.hud.payment_standards.sro_share_of_zero_bedroom
        return where(sro, standard * sro_share, standard)
