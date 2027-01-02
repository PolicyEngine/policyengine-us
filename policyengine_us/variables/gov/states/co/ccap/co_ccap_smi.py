from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.co_ccap_parameter_instant import (
    co_ccap_parameter_instant,
)
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class co_ccap_smi(Variable):
    value_type = float
    entity = SPMUnit
    label = "State median income for Colorado CCAP"
    unit = USD
    documentation = "The state median income used to determine eligibility for Colorado's Child Care Assistance Program. This differs from the HHS definition by basing it on the prior year if before October, and dividing by 12."
    definition_period = MONTH

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        state_code = spm_unit.household("state_code_str", period.this_year)
        instant_str = co_ccap_parameter_instant(period)
        return smi(size, state_code, instant_str, parameters) / MONTHS_IN_YEAR


def co_ccap_smi_limit(spm_unit, period, parameters, rate):
    size = spm_unit("spm_unit_size", period.this_year)
    in_colorado = spm_unit.household("state_code_str", period.this_year) == "CO"
    # An earlier year without a reported state still needs Colorado’s ceiling.
    reported_smi = spm_unit("co_ccap_smi", period)
    # Keep both medians at the same precision as income at the cent boundary.
    monthly_smi = where(
        in_colorado,
        reported_smi,
        (
            smi(size, "CO", co_ccap_parameter_instant(period), parameters)
            / MONTHS_IN_YEAR
        ).astype(reported_smi.dtype),
    )
    calculated_limit = np.round(monthly_smi * rate, 2)
    # The published ceiling can change with a new edition during a program year.
    p = parameters(period).gov.states.co.ccap.published_smi_limit
    published_limit = np.select(
        [size == 1, size == 4], [p.one_person, p.four_people]
    ).astype(calculated_limit.dtype)
    return where(published_limit > 0, published_limit, calculated_limit)
