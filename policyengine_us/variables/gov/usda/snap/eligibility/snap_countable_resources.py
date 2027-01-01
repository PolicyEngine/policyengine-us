from policyengine_us.model_api import *


class snap_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP countable resources"
    documentation = (
        "Countable resources tested against SNAP resource limits: the "
        "unit's SNAP assets, less the resources of members who receive SSI "
        "or public assistance (TANF cash), which 7 CFR 273.8(e)(17) "
        "excludes, and the resources of excluded institution residents "
        "under 7 CFR 273.11(d)."
    )
    unit = USD
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.8#p-273.8(e)(17)"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        sources = parameters(period).gov.usda.snap.asset_test.sources
        person_resources = max_(add(person, period.this_year, sources), 0)
        excluded = person("is_snap_resource_excluded_person", period)
        excluded_resources = spm_unit.sum(where(excluded, person_resources, 0))
        total = spm_unit("snap_assets", period.this_year)
        # Subtracting stored 32-bit amounts can leave a fraction of a cent.
        counted = np.round(max_(total - excluded_resources, 0), 2)
        return where(spm_unit.all(excluded), 0, counted)
