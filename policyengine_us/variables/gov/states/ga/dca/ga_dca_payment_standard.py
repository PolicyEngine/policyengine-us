from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.payment_standards import ga_dca_schedules


class ga_dca_payment_standard(Variable):
    value_type = float
    entity = Household
    definition_period = MONTH
    label = "Georgia DCA Housing Choice Voucher payment standard"
    documentation = (
        "The family standard for the current voucher and dwelling. When a HAP "
        "contract start is supplied, regular reexaminations are assumed to occur "
        "on its anniversary, with timely written notice. A reported additional "
        "determination can apply a schedule sooner. A household may supply its "
        "actual agency standard when its size, notice or contract history differs."
    )
    unit = USD
    defined_for = StateCode.GA
    reference = (
        "https://dca.georgia.gov/housing-choice-voucher/participants/participant-info-documents-downloads",
        "https://dca.georgia.gov/housing-choice-voucher/housing-choice-voucher/portability",
        "https://www.law.cornell.edu/cfr/text/24/982.604",
        "https://www.law.cornell.edu/cfr/text/24/982.505#c",
        # PDF pages 261-263.
        "https://dca.georgia.gov/document/document/administrative-plan-122026/download#page=261",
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
        sro = household("is_sro", year)
        unit_size = where(sro, 0, household("bedrooms", year))
        voucher_size = household("hud_voucher_bedrooms", year)
        sro_share = parameters(
            period
        ).gov.hud.payment_standards.sro_share_of_zero_bedroom

        def family_rate(start):
            rates = schedules[start].reindex(locations).fillna(0).to_numpy()
            # Published schedules end at seven bedrooms.
            row = np.arange(len(unit_size))
            unit = rates[row, np.clip(unit_size, 0, rates.shape[1] - 1)]
            voucher = rates[row, np.clip(voucher_size, 0, rates.shape[1] - 1)]
            return min_(where(sro, unit * sro_share, unit), voucher)

        current = family_rate(effective[-1])
        contract = (
            household("ga_dca_hap_contract_start_date", period)
            .astype("datetime64[M]")
            .astype(int)
        )
        # Zero is the date input's default month (January 1970).
        continuing = (contract > 0) & (contract < month)
        if not np.any(continuing):
            return current

        extra_review = (
            household("ga_dca_hap_redetermination_date", period)
            .astype("datetime64[M]")
            .astype(int)
        )
        protection = parameters(period).gov.states.ga.dca.hcv.decrease_protection_months
        held = []
        previous = award = current
        known = np.ones_like(continuing)
        for index, start in enumerate(effective):
            rate = current if start == effective[-1] else family_rate(start)
            if not index:
                award = rate
            else:
                # Only protect a rate that was actually used for this contract.
                floor = where(
                    known & (contract < start) & (rate < previous),
                    min_(award, previous),
                    0,
                )
                held.append((start + protection, floor))

            # During one published schedule, only the latest determination
            # matters: its current rate is constant and older floors can expire.
            end = effective[index + 1] - 1 if index + 1 < len(effective) else month
            regular = end - (end - contract) % MONTHS_IN_YEAR
            review = max_(regular, where(extra_review <= end, extra_review, 0))
            revised = rate
            for expires, floor in held:
                revised = where(review < expires, max_(revised, floor), revised)
            reviewed = (review >= start) & (review >= contract)
            award = where(reviewed, revised, award)
            previous = rate
            # A location missing from a schedule leaves no rate last used until
            # the next review under a schedule that lists it; until then the
            # current published rate applies.
            listed = locations.isin(schedules[start].index)
            gap = ~listed & (end >= contract)
            held = [(expires, where(gap, 0, floor)) for expires, floor in held]
            known = (known & ~gap) | (listed & reviewed)
        return where(continuing & known, award, current)
