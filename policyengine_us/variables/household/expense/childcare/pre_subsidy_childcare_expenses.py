from policyengine_us.model_api import *


class pre_subsidy_childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "Pre subsidy child care expenses"
    definition_period = YEAR
    unit = USD

    def formula(person, period, parameters):
        # Split the SPM unit's bill evenly among the members it pays for.
        spm_unit = person.spm_unit
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        shares_bill = person("shares_childcare_bill", period)
        sharers = spm_unit.sum(shares_bill)
        share = np.zeros_like(bill)
        mask = sharers > 0
        share[mask] = bill[mask] / sharers[mask]
        return share * shares_bill
