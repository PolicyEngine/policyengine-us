from policyengine_us.model_api import *


class WYPowerShelterStatus(Enum):
    UNSPECIFIED = "No shelter status reported"
    QUALIFIED = "Shelter qualified (code N)"
    SUPPLIED = "Supplied shelter"
    SUBSIDIZED = "Government housing subsidy (code R)"


class wy_power_shelter_status(Variable):
    value_type = Enum
    possible_values = WYPowerShelterStatus
    default_value = WYPowerShelterStatus.UNSPECIFIED
    entity = SPMUnit
    label = "Reported Wyoming POWER shelter status"
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/#header-1570506530635",
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-1500-extended-menu/",
    )
    documentation = (
        "Report the month in which shelter status changes. "
        "The latest report for the unit applies until a new status is reported."
    )


def _dated_shelter_input(value, default_period):
    if isinstance(value, dict):
        return value
    return {str(default_period): value}


def normalize_wy_power_shelter_overrides(situation, default_period):
    """Preserve omitted entries when households use the Boolean shelter input."""
    units = situation.get("spm_units")
    if not isinstance(units, dict):
        return
    for unit in units.values():
        if not isinstance(unit, dict) or "wy_power_shelter_qualified" not in unit:
            continue
        overrides = _dated_shelter_input(
            unit.pop("wy_power_shelter_qualified"), default_period
        )
        reports = _dated_shelter_input(
            unit.get("wy_power_shelter_status", {}), default_period
        )
        unit["wy_power_shelter_status"] = {
            **reports,
            **{
                month: "QUALIFIED" if qualified else "SUPPLIED"
                for month, qualified in overrides.items()
                if qualified is not None
            },
        }
