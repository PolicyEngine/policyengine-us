from importlib import import_module

from policyengine_us.model_api import *

entry_or_calculated = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.rates._child_entries"
).entry_or_calculated


class INCCDFCountyRateCategory(Enum):
    LICENSED_CENTER = "Licensed center"
    LICENSED_CENTER_PTQ_2 = "Licensed center, Paths to QUALITY Level 2"
    LICENSED_CENTER_PTQ_3 = "Licensed center, Paths to QUALITY Level 3"
    LICENSED_CENTER_PTQ_4 = "Licensed center, Paths to QUALITY Level 4"
    LICENSED_HOME = "Licensed home"
    LICENSED_HOME_PTQ_2 = "Licensed home, Paths to QUALITY Level 2"
    LICENSED_HOME_PTQ_3 = "Licensed home, Paths to QUALITY Level 3"
    LICENSED_HOME_PTQ_4 = "Licensed home, Paths to QUALITY Level 4"
    REGISTERED_MINISTRY = "Registered ministry"
    REGISTERED_MINISTRY_PTQ_1 = "Registered ministry, Paths to QUALITY Level 1"
    REGISTERED_MINISTRY_PTQ_2 = "Registered ministry, Paths to QUALITY Level 2"
    REGISTERED_MINISTRY_PTQ_3 = "Registered ministry, Paths to QUALITY Level 3"
    REGISTERED_MINISTRY_PTQ_4 = "Registered ministry, Paths to QUALITY Level 4"
    EXEMPT_CENTER = "Exempt center"
    ACCREDITED_EXEMPT_CENTER = "Accredited exempt center"
    EXEMPT_HOME = "Exempt home"


class in_ccdf_county_rate_category(Variable):
    value_type = Enum
    entity = Person
    possible_values = INCCDFCountyRateCategory
    default_value = INCCDFCountyRateCategory.LICENSED_CENTER
    definition_period = MONTH
    defined_for = StateCode.IN
    label = "Indiana CCDF provider category in the county rate sheets"
    reference = (
        "https://www.in.gov/fssa/carefinder/files/MarionReimbRateCCDF.pdf#page=1"
    )

    def formula(person, period, parameters):
        return INCCDFCountyRateCategory.encode(calculated_rate_category(person, period))


def calculated_rate_category(person, period):
    provider_type = person("in_ccdf_provider_type", period).decode_to_str()
    ptq_level = person("in_ccdf_ptq_level", period).decode_to_str()
    # Each sheet prints one row for each kind of exempt provider, and a
    # Level 1 row for registered ministries only.
    licensed = np.isin(provider_type, ["LICENSED_CENTER", "LICENSED_HOME"])
    ministry = provider_type == "REGISTERED_MINISTRY"
    has_level_row = (licensed & ~np.isin(ptq_level, ["BASE", "PTQ_1"])) | (
        ministry & (ptq_level != "BASE")
    )
    level_row = np.char.add(np.char.add(provider_type, "_"), ptq_level)
    return np.where(has_level_row, level_row, provider_type)


def child_rate_category(person, period):
    return entry_or_calculated(
        person,
        "in_ccdf_county_rate_category",
        period,
        lambda: calculated_rate_category(person, period),
    )
