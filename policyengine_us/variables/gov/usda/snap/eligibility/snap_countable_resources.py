from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.non_cash.meets_tanf_non_cash_asset_test import (
    exact_amount,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    own_entries,
)


class snap_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP countable resources"
    documentation = (
        "SNAP excludes the resources of SSI and public assistance recipients "
        "and of ineligible students, who are nonhousehold members. Resources "
        "of members excluded solely for immigration status still count. "
        "An annual snap_assets entry includes any excluded people's savings."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.8#p-273.8(e)(17)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        sources = parameters(period).gov.usda.snap.asset_test.sources
        year = period.this_year
        student = person("is_snap_ineligible_student", period)
        excluded = person("is_snap_resource_excluded_person", period) | student
        total = spm_unit("snap_assets", year)
        supplied = has_input_for_period(spm_unit.simulation, "snap_assets", year)
        if supplied:
            # Core fills missing rows with zero. An explicit zero still governs.
            entries = own_entries(spm_unit, "snap_assets", [year])
            if entries is not None:
                supplied = np.array([value is not None for (value,) in entries])
                total = where(supplied, total, add(spm_unit, year, sources))

        balances = max_(add(person, year, sources), 0)
        resources = total - spm_unit.sum(where(excluded, balances, 0))
        has_student = spm_unit.any(student)
        if has_student.any():
            # Subtracting a large student account from a rounded unit total
            # can erase the cent that puts a household over the limit.
            amounts = [exact_amount(person(source, year)) for source in sources]
            balances = max_(np.add.reduce(amounts), 0)
            included = spm_unit.sum(where(excluded, 0, balances))
            removed = spm_unit.sum(where(excluded, balances, 0))
            counted = where(supplied, exact_amount(total) - removed, included)
            resources = where(has_student, np.round(counted, 2), resources)
        return where(spm_unit.all(excluded), 0, max_(resources, 0))
