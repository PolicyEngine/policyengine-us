from policyengine_us.model_api import *


class ms_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF resources eligibility"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2018/02/MDHS_TANF-Eligibility-Flyer.pdf",
        # PDF pages 407, 411, 420-421, 428
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=407",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000566c.pdf#page=4",
        "https://www.mdhs.ms.gov/help/tanf/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf.resources
        # Inputs are stored as float32, so compare whole cents with the limit.
        household_assets = round_to_cents(
            spm_unit("spm_unit_cash_assets", period.this_year)
        )
        return household_assets <= p.limit

    def formula_2019_07(spm_unit, period, parameters):
        # Property counts from July 1, 2019, when every TANF family's resources
        # became subject to evaluation (TANF State Plan, PDF p. 4).
        p = parameters(period).gov.states.ms.dhs.tanf.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        reported_equity = spm_unit("ms_tanf_reported_real_estate_equity", period)
        # Property other than the home shares the limit with cash (PDF p. 420).
        # Only a report counts: the household's equity inputs show neither who
        # owns the property nor whether it is exempt (PDF pp. 407, 411, 421, 428).
        # Round the sum of float32 inputs to cents before comparing.
        countable_resources = np.round(
            (max_(cash_assets, 0) + max_(reported_equity, 0)).astype(np.float64),
            2,
        )
        return countable_resources <= p.limit
