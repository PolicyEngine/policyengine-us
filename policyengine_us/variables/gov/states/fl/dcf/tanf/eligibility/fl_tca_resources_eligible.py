from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    add_units_of_family,
    gets_ssi,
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
    Count the family's savings except those of SSI recipients (DCF 2220.0409).
    Parent IDs can link a family between SPM units. Nothing
    shows whose savings an entry of spm_unit_cash_assets holds, so such an entry counts
    for each family that comes from the SPM unit.
    """

    def formula(spm_unit, period, parameters):
        # Per Florida DCF: Countable assets must be <= $2,000
        p = parameters(period).gov.states.fl.dcf.tanf.resources
        year = period.this_year
        families = with_linked_families(spm_unit, period, parameters)
        person = families.members
        savings = np.zeros(person.count)
        for source in ("bank_account_assets", "stock_assets", "bond_assets"):
            amount = person(source, year)
            # Restore cents only if they round-trip through the stored dtype.
            # Keep real fractions of a cent until the family total is rounded.
            cents = np.round(amount.astype(np.float64), 2)
            savings += where(cents.astype(amount.dtype) == amount, cents, amount)
        savings = where(gets_ssi(person, period), 0, savings)
        simulation = spm_unit.simulation
        total = "spm_unit_cash_assets"
        if has_input_for_period(simulation, total, year):
            # Core fills other units with zero. Distinguish that default from
            # a reported zero. An input array without individual entries covers all units.
            situation = (
                getattr(simulation, "situation_input", None)
                or getattr(simulation, "_ltss_builder_input", None)
                or {}
            )
            supplied = []
            for record in situation.get("spm_units", {}).values():
                value = record.get(total)
                if isinstance(value, dict):
                    value = value.get(str(year), value.get(year.start.year))
                supplied.append(value is not None)
            if any(supplied):
                savings = where(
                    spm_unit.project(np.resize(supplied, spm_unit.count)), 0, savings
                )
            else:
                savings = np.zeros(person.count)
            reported = spm_unit(total, year).astype(np.float64)
            assets = add_units_of_family(families, reported) + families.sum(savings)
        else:
            assets = families.sum(savings)
        # A half cent at the ceiling rounds up, including for float64 inputs.
        return np.floor(assets * 100 + 0.5) <= p.asset_limit * 100
