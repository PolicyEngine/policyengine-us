from policyengine_us.model_api import *


class ms_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF resources eligibility"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2018/02/MDHS_TANF-Eligibility-Flyer.pdf",
        # PDF pages 420-421
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=420",
        "https://www.mdhs.ms.gov/help/tanf/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        reported_equity = spm_unit("ms_tanf_reported_real_estate_equity", period)
        other_equity = spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
        rental_equity = spm_unit.household(
            "household_rental_property_equity", period.this_year
        )
        # A household total cannot establish ownership across SPM units.
        whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        household_equity = where(
            whole_household, max_(other_equity, 0) + max_(rental_equity, 0), 0
        )
        real_estate_equity = where(
            reported_equity >= 0, reported_equity, household_equity
        )
        # Round the sum of float32 inputs to cents before comparing.
        countable_resources = np.round(
            (max_(cash_assets, 0) + real_estate_equity).astype(np.float64),
            2,
        )
        return countable_resources <= p.limit
