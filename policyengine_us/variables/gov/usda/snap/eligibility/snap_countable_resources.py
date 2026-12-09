from policyengine_us.model_api import *


class snap_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP countable resources"
    documentation = (
        "Liquid resources counted against the SNAP resource limit: the "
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
        person_resources = add(person, period.this_year, sources)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # TANF is modeled for the whole SPM unit, so every member of a unit
        # with TANF cash counts as a PA recipient. The regulation applies per
        # member; this approximation never changes eligibility, because any
        # TANF cash already makes the unit categorically eligible
        # (meets_snap_categorical_eligibility).
        unit_receives_tanf = (add(spm_unit, period, ["tanf"]) > 0) | spm_unit(
            "receives_tanf", period
        )
        excluded = receives_ssi | spm_unit.project(unit_receives_tanf)
        excluded_resources = spm_unit.sum(where(excluded, person_resources, 0))
        total = spm_unit("snap_assets", period.this_year)
        return max_(total - excluded_resources, 0)
