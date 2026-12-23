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
        "https://www.sos.ms.gov/adminsearch/ACCode/00000566c.pdf#page=4",
        "https://www.mdhs.ms.gov/help/tanf/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf.resources
        household_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        return household_assets <= p.limit

    def formula_2019_07(spm_unit, period, parameters):
        # Property counts from July 1, 2019, when every TANF family's resources
        # became subject to evaluation (TANF State Plan, PDF p. 4).
        p = parameters(period).gov.states.ms.dhs.tanf.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        reported_equity = spm_unit("ms_tanf_reported_real_estate_equity", period)
        other_equity = spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
        # Property other than the home counts unless the family shows that it is
        # exempt or inaccessible (PDF pp. 407, 428-429), which it does by
        # reporting. A household total cannot establish ownership across SPM
        # units, or show whether an adult outside the assistance unit owns the
        # property. It stands in only for a unit that covers the household and
        # has no such adult.
        whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        outsider = spm_unit.members("ms_tanf_is_adult_outside_assistance_unit", period)
        uses_household_total = whole_household & ~spm_unit.any(outsider)
        # The household rental input is left out because it can include a rented
        # second house on the home tract, which is exempt (PDF p. 411).
        household_equity = where(uses_household_total, max_(other_equity, 0), 0)
        real_estate_equity = where(
            reported_equity >= 0, reported_equity, household_equity
        )
        # Round the sum of float32 inputs to cents before comparing.
        countable_resources = np.round(
            (max_(cash_assets, 0) + real_estate_equity).astype(np.float64),
            2,
        )
        return countable_resources <= p.limit
