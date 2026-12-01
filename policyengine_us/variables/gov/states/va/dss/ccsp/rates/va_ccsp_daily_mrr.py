from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.ccsp.rates.va_ccsp_provider_type import (
    VACCSPProviderType,
)


class va_ccsp_daily_mrr(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Virginia CCSP daily maximum reimbursable rate"
    defined_for = StateCode.VA
    # PDF pages 83, 143-158
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=83"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.va.dss.ccsp.maximum_reimbursement_rate
        full_day_rate = _provider_rate(person, period, p.center, p.family_day_home)
        is_full_day = person("va_ccsp_is_full_day", period.this_year)
        return where(is_full_day, full_day_rate, full_day_rate * p.part_day_factor)

    def formula_2023_07_01(person, period, parameters):
        p = parameters(period).gov.states.va.dss.ccsp.maximum_reimbursement_rate
        full_day_rate = _provider_rate(person, period, p.center, p.family_day_home)
        part_day_rate = _provider_rate(
            person, period, p.center_part_day, p.family_day_home_part_day
        )
        is_full_day = person("va_ccsp_is_full_day", period.this_year)
        return where(is_full_day, full_day_rate, part_day_rate)


def _provider_rate(person, period, center, family_day_home):
    year = period.this_year
    region = person.household("va_ccsp_ready_region", year)
    provider_type = person("va_ccsp_provider_type", year)
    age_group = person("va_ccsp_care_age_group", year)
    is_center = provider_type == provider_type.possible_values.CENTER
    return where(is_center, center[region][age_group], family_day_home[region])
