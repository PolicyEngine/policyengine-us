from policyengine_us.model_api import *


class ct_tfa_countable_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Countable vehicle equity for Connecticut TFA"
    definition_period = MONTH
    quantity_type = STOCK
    unit = USD
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm8---special-programs-saga-jobs-first-program/8550_15.doc?rev=cfa5e404b9254f7e8d87c07c46563c6f"
    defined_for = StateCode.CT

    def formula_2017_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa.resource
        reported_total = spm_unit("ct_tfa_vehicle_equity", period)
        single_unit_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        household_equity = spm_unit.household(
            "household_vehicles_equity", period.this_year
        )
        legacy_equity = where(single_unit_household, max_(household_equity, 0), 0)
        total_equity = where(reported_total >= 0, reported_total, legacy_equity)

        # UPM § 8550.15(A)(14) exempts self-support vehicles separately.
        self_support = spm_unit("ct_tfa_self_support_exempt_vehicle_equity", period)
        reported_highest = spm_unit("ct_tfa_highest_vehicle_equity", period)
        highest_equity = where(reported_highest >= 0, reported_highest, total_equity)
        transport_equity = spm_unit(
            "ct_tfa_highest_disability_transport_vehicle_equity", period
        )
        ordinary_exclusion = min_(highest_equity, p.vehicle_equity_exclusion)
        # The assistance unit can take the larger exclusion for one vehicle.
        exclusion = max_(ordinary_exclusion, transport_equity)
        # Recover whole cents from each float32 amount before subtraction.
        total_cents = np.rint(total_equity.astype(np.float64) * 100)
        exclusion_cents = np.rint(exclusion.astype(np.float64) * 100)
        self_support_cents = np.rint(max_(self_support, 0).astype(np.float64) * 100)
        return max_(total_cents - self_support_cents - exclusion_cents, 0) / 100
