from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class dc_tanf_payment_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "DC TANF recipient whose grant is too small to be paid"
    definition_period = MONTH
    # School meals and Head Start count months, so a year adds the months up.
    quantity_type = FLOW
    defined_for = StateCode.DC
    documentation = (
        "Whether the family is eligible for TANF and takes it up, but its grant "
        "before a work sanction is above $0 and below the minimum. Such a family "
        '"shall continue to be considered eligible for TANF for all other '
        'purposes".'
    )
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.51"

    def formula(spm_unit, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            # The payment standard has no value before then.
            return spm_unit.filled_array(False, dtype=bool)
        # An entered payment decides its own month for the family that entered it, and
        # an entered total the whole year. One family's entered total stores zero for
        # all the others.
        year = period.this_year
        names = {"tanf", "tanf_if_takes_up"}
        if _payment_decides(spm_unit, year, names, parameters, {"dc_tanf"}):
            return spm_unit.filled_array(False, dtype=bool)
        # The grant and the comparison are the ones of dc_tanf.
        standard_payment = spm_unit("dc_tanf_standard_payment", period)
        countable_income = spm_unit("dc_tanf_countable_income", period)
        grant = max_(
            standard_payment.astype(np.float64) - countable_income.astype(np.float64),
            0,
        )
        check = np.floor(np.round(grant, 3))
        minimum = parameters(period).gov.states.dc.dhs.tanf.minimum_payment
        too_small = (grant > 0) & (check < minimum)
        too_small = too_small & ~reported(spm_unit, "dc_tanf", period)
        takes_up = spm_unit("takes_up_tanf_if_eligible", year)
        return takes_up & spm_unit("dc_tanf_eligible", period) & too_small
