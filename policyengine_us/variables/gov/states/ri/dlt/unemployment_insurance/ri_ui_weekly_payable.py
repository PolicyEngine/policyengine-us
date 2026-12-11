from policyengine_us.model_api import *


class ri_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island UI weekly payable benefit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-42/28-42-3.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-7.htm",
    )
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        wba = person("ri_ui_weekly_benefit_amount", period)
        base_payable = person("ri_ui_weekly_base_payable", period)
        full_allowance = person("ri_ui_dependent_allowance", period)
        # § 28-44-6(b)(1) prorates the unrounded allowance, and (b)(4) floors
        # the payable total once. Calculate in cents to avoid float32 values
        # just below an exact dollar producing a spurious additional floor.
        full_cents, base_cents, wba_cents = (
            np.round(np.asarray(value, dtype=np.float64) * 100).astype(np.int64)
            for value in (full_allowance, base_payable, wba)
        )
        # A zero rate occurs only outside Rhode Island, where defined_for
        # masks the result; the guard avoids an integer division by zero.
        allowance = (full_cents * base_cents) // (np.maximum(wba_cents, 1) * 100)
        return base_payable + allowance
