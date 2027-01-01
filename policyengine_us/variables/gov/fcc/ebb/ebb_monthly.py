from policyengine_us.model_api import *
from policyengine_us.variables.gov.fcc.ebb.ebb_first_month import ebb_start
from policyengine_us.variables.gov.fcc.ebb.ebb import (
    monthly_broadband_cost,
    monthly_ebb_discount,
)


class ebb_monthly(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Calculated Emergency Broadband Benefit for the billing month"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        # An annual override supplies no payment dates, even for a unit
        # that would otherwise qualify for a calculated legacy discount.
        if has_input_for_period(spm_unit.simulation, "ebb", year):
            return 0
        tribal = spm_unit.household("is_on_tribal_land", year)
        cost = monthly_broadband_cost(spm_unit, year, period)
        discount = monthly_ebb_discount(
            spm_unit, year, parameters, parameters(period.stop).gov.fcc, tribal, cost
        )
        started = ebb_start(spm_unit, year, parameters) <= period.start.month
        return where(spm_unit("is_ebb_eligible", year) & started, discount, 0)
