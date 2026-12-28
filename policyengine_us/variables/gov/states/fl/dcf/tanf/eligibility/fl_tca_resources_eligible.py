from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    add_units_of_family,
    with_linked_families,
)


class fl_tca_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Florida TCA resource eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.myflfamilies.com/services/public-assistance/temporary-cash-assistance",
    )
    defined_for = StateCode.FL
    documentation = """
    The savings of everybody in the SPM unit count. If parent ids link a family between
    SPM units (see fl_tca_is_in_filing_unit), its own people's savings count. Nothing
    shows whose savings an entry of spm_unit_cash_assets holds, so such an entry counts
    for each family that comes from the SPM unit.
    """

    def formula(spm_unit, period, parameters):
        # Per Florida DCF: Countable assets must be <= $2,000
        p = parameters(period).gov.states.fl.dcf.tanf.resources
        year = period.this_year
        assets = spm_unit("spm_unit_cash_assets", year).astype(float)
        # Parent ids can link a family between SPM units (see family_units).
        families = with_linked_families(spm_unit, period, parameters)
        if families is not spm_unit:
            sources = ["bank_account_assets", "stock_assets", "bond_assets"]
            of_unit = assets - add(spm_unit, year, sources)
            of_people = add(families, year, sources)
            assets = add_units_of_family(families, of_unit) + of_people
        # Whole cents in 64 bits, whether or not ids link a family in the calculation.
        return np.round(assets, 2) <= p.asset_limit
