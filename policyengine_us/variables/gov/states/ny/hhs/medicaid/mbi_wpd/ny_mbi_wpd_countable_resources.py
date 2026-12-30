from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed.ssi_resources_deemed_from_ineligible_parent import (
    _ssi_parental_resource_pool,
)
from policyengine_us.variables.gov.states.ny.hhs.medicaid.mbi_wpd._ny_mbi_wpd_budget import (
    ssi_related,
)


class ny_mbi_wpd_countable_resources(Variable):
    value_type = float
    entity = Person
    label = "New York MBI-WPD countable resources including family resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.NY
    reference = (
        # PDF pages 85-86
        "https://www.health.ny.gov/health_care/medicaid/reference/mrg/resources.pdf#page=85",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/program/buy_in/docs/working_people_with_disabilities.pdf#page=7",
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/gis/26ma05_att1.pdf#page=2",
    )

    def formula(person, period, parameters):
        gov = parameters(period).gov
        p = gov.states.ny.hhs.medicaid.mbi_wpd
        # Both spouses' resources count even when only one income counts.
        # The SSI resource input excludes retirement plans, the home and car.
        resources = person("ssi_countable_resources", period.this_year)
        combined = _ssi_couple_total(person, period.this_year, resources)
        age = person("age_in_month", period)
        child = (age < p.child_age_limit) & ssi_related(person, period)
        if not child.any():
            return combined
        limits = gov.ssa.ssi.eligibility.resources.limit
        parents, count, pool = _ssi_parental_resource_pool(person, period, resources)
        allowance = where(count > 1, limits.couple, limits.individual)
        children = np.bincount(pool, weights=child.astype(float))[pool]
        share = max_(parents - allowance, 0) / max_(children, 1)
        return combined + where(child, share, 0)
