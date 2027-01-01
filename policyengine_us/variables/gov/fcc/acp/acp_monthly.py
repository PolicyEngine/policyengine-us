from policyengine_us.model_api import *
from policyengine_us.variables.gov.fcc.acp.acp_first_month import acp_start
from policyengine_us.variables.gov.fcc.acp.acp import monthly_acp_discount


class acp_monthly(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Calculated Affordable Connectivity Program discount for the billing month"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        if has_input_for_period(spm_unit.simulation, "acp", year):
            return 0
        discount = monthly_acp_discount(
            spm_unit,
            year,
            parameters,
            period,
            spm_unit.household("is_on_tribal_land", year),
            spm_unit("ebb", year) > 0,
            has_input_for_period(spm_unit.simulation, "ebb", year),
        )
        started = acp_start(spm_unit, year, parameters) <= period.start.month
        return where(spm_unit("is_acp_eligible", year) & started, discount, 0)
