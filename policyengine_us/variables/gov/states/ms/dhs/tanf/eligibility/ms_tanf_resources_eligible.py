from policyengine_us.model_api import *


class ms_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Mississippi TANF resources eligibility"
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2018/02/MDHS_TANF-Eligibility-Flyer.pdf",
        # PDF pages 407, 411, 420-421, 428-429
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=407",
        "https://www.mdhs.ms.gov/help/tanf/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        reported_equity = spm_unit("ms_tanf_reported_real_estate_equity", period)
        other_equity = spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
        # Property other than the home counts unless the family shows that it is
        # exempt or inaccessible (PDF pp. 407, 428-429), which it does by
        # reporting. A household total cannot establish ownership across SPM
        # units, so it stands in only for a unit that covers the household.
        whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        # The household rental input is left out because it can include a rented
        # second house on the home tract, which is exempt (PDF p. 411).
        household_equity = where(whole_household, max_(other_equity, 0), 0)
        real_estate_equity = where(
            reported_equity >= 0, reported_equity, household_equity
        )
        # Round the sum of float32 inputs to cents before comparing.
        countable_resources = np.round(
            (max_(cash_assets, 0) + real_estate_equity).astype(np.float64),
            2,
        )
        return countable_resources <= p.limit
