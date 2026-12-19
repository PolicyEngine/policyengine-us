from policyengine_us.model_api import *


class snap_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP countable resources"
    documentation = (
        "Countable resources tested against SNAP resource limits: the "
        "unit's SNAP assets, less the resources of members who receive SSI "
        "or public assistance (TANF cash), which 7 CFR 273.8(e)(17) "
        "excludes."
    )
    unit = USD
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.8#p-273.8(e)(17)"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        sources = parameters(period).gov.usda.snap.asset_test.sources
        person_resources = max_(add(person, period.this_year, sources), 0)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # TANF cash is modeled at the SPM-unit level (annual `tanf` or monthly
        # `receives_tanf`), so every member of a unit receiving TANF is treated
        # as a PA recipient (known unit-level TANF modeling limitation).
        unit_receives_tanf = (spm_unit("tanf", period.this_year) > 0) | spm_unit(
            "receives_tanf", period
        )
        excluded = receives_ssi | spm_unit.project(unit_receives_tanf)
        excluded_resources = spm_unit.sum(where(excluded, person_resources, 0))
        total = spm_unit("snap_assets", period.this_year)
        return where(spm_unit.all(excluded), 0, max_(total - excluded_resources, 0))
