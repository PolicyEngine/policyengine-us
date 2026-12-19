from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.payment_standards import ga_dca_schedules


class ga_dca_payment_standard(Variable):
    value_type = float
    entity = Household
    definition_period = MONTH
    label = "Georgia DCA Housing Choice Voucher payment standard"
    documentation = (
        "The published rate for the dwelling's size, ZIP code and county. A "
        "household that reports housing assistance is assumed to have held its "
        "voucher contract since before any decrease, so it keeps the higher "
        "earlier rate for the protection period."
    )
    unit = USD
    defined_for = StateCode.GA
    reference = (
        "https://dca.georgia.gov/housing-choice-voucher/participants/participant-info-documents-downloads",
        "https://dca.georgia.gov/housing-choice-voucher/housing-choice-voucher/portability",
        "https://www.law.cornell.edu/cfr/text/24/982.505#c",
        # PDF pages 262-263.
        "https://dca.georgia.gov/document/document/administrative-plan-122026/download#page=262",
        # A single room uses 75 percent of the zero-bedroom standard.
        "https://www.law.cornell.edu/cfr/text/24/982.604#a",
    )

    def formula(household, period, parameters):
        schedules = ga_dca_schedules()
        month = np.datetime64(period.start.date, "M").astype(int)
        effective = [start for start in schedules if start <= month]
        if not effective:
            return 0

        year = period.this_year
        locations = pd.MultiIndex.from_arrays(
            [household("county_fips", year), household("zip_code", year)]
        )
        is_sro = household("is_sro", year)
        bedrooms = where(is_sro, 0, household("bedrooms", year))

        def published_rate(start):
            rates = schedules[start].reindex(locations).fillna(0).to_numpy()
            # Published schedules end at seven bedrooms.
            column = np.clip(bedrooms, 0, rates.shape[1] - 1)
            return rates[np.arange(len(column)), column]

        current = published_rate(effective[-1])
        p = parameters(period).gov
        protection = p.states.ga.dca.hcv.decrease_protection_months
        protected = current
        for start, replaced in zip(effective, effective[1:]):
            if month < replaced + protection:
                protected = max_(protected, published_rate(start))

        # A location missing from the current schedule has no DCA rate to pay.
        under_contract = add(household, year, ["receives_housing_assistance"]) > 0
        standard = where(under_contract & (current > 0), protected, current)
        return where(is_sro, standard * p.hud.fmr.sro_share_of_zero_bedroom, standard)
