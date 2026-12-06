from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wy.dfs.power.wy_power_shelter_status import (
    WYPowerShelterStatus,
)


class wy_power_shelter_qualified(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wyoming POWER shelter qualified"
    definition_period = MONTH
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=16",  # W.S. 42-2-106(b)
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/#header-1570506530635",  # Section 905(B)
    )
    defined_for = StateCode.WY
    default_value = True
    # Shelter qualified (Code N) applies when the unit is responsible for
    # paying all or a portion of shelter costs.
    #
    # Set to False (shelter disqualified) when:
    # - Code Y: No obligation to pay shelter costs (completely furnished)
    # - Code R: Unit lives in government housing subsidy
    # - Code M: Minor parent with dependent children living with parent(s),
    #           adult relative, or court-appointed guardian/custodian
    # - Code S: Unit excludes an individual due to receiving SSI

    def formula(spm_unit, period, parameters):
        simulation = spm_unit.simulation
        branch = simulation.branch_name
        annual_assistance = spm_unit.get_holder("receives_housing_assistance")
        year = period.this_year
        qualified = True
        if year in annual_assistance.get_input_periods(branch):
            qualified = ~spm_unit("receives_housing_assistance", year)

        # Flat inputs and explicit array inputs still use the Boolean holder.
        legacy = spm_unit.get_holder("wy_power_shelter_qualified")
        last_override = max(
            (
                month
                for month in legacy.get_input_periods(branch)
                if month.start < period.start
            ),
            key=lambda month: (month.start, month.size),
            default=None,
        )
        if last_override is not None:
            qualified = legacy.get_array(last_override, branch)

        # Apply each report to the units that supplied it. A later report
        # replaces an earlier decision for that unit.
        reports = spm_unit.get_holder("wy_power_shelter_status")
        for month in sorted(reports.get_input_periods(branch), key=lambda p: p.start):
            if month.start > period.start:
                break
            if last_override is not None and month.start <= last_override.start:
                continue
            reported = spm_unit("wy_power_shelter_status", month)
            qualified = where(
                reported == WYPowerShelterStatus.UNSPECIFIED,
                qualified,
                reported == WYPowerShelterStatus.QUALIFIED,
            )
        return qualified
