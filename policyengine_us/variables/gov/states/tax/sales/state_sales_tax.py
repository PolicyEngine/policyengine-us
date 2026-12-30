from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class state_sales_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "State sales tax"
    unit = USD
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.irs.deductions.itemized.salt_and_real_estate.state_sales_tax_table
        # Schedule A, Optional Sales Tax Tables. Before 2018 use Form 1040
        # line 6d. Later columns count the filer, joint spouse and dependents.
        if period.start.year <= 2017:
            size = tax_unit("exemptions_count", period)
        else:
            # In a child-only unit Core can mark every member as a
            # dependent. Do not add a fictitious filer to those members.
            dependents = tax_unit("tax_unit_dependents", period)
            size = dependents + (dependents < tax_unit.nb_persons())
            size = size + tax_unit("tax_unit_is_joint", period)
        # A supplied size can also represent a non-joint spouse allowed
        # under Pub. 501. Core pads omitted sizes in other returns with zero.
        simulation = tax_unit.simulation
        if has_input_for_period(simulation, "tax_unit_size", period):
            entered = tax_unit("tax_unit_size", period)
            situation = (
                getattr(simulation, "situation_input", None)
                or getattr(simulation, "_ltss_builder_input", None)
                or {}
            )
            rows = situation.get("tax_units", {})
            supplied = []
            for row in rows.values():
                value = row.get("tax_unit_size")
                if isinstance(value, dict):
                    value = value.get(str(period), value.get(period.start.year))
                supplied.append(value is not None)
            if any(supplied) and tax_unit.count % len(rows) == 0:
                mask = np.tile(supplied, tax_unit.count // len(rows))
                size = where(mask | (entered != 0), entered, size)
            else:
                size = entered
        capped_unit_size = np.clip(size.astype(int), 1, 6)
        income_bracket = max_(tax_unit("state_sales_tax_income_bracket", period), 1)
        state_code = tax_unit.household("state_code", period)
        return p.tax[state_code][capped_unit_size][income_bracket]
