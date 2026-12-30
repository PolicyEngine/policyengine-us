from policyengine_us.model_api import *


class mi_homestead_property_tax_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Michigan homestead property tax credit"
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-508",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-520",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/MI-1040CR.pdf#page=1",
        "https://www.legislature.mi.gov/Publications/TaxpayerGuide.pdf#page=16",
    )
    defined_for = StateCode.MI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.tax.income.credits.homestead_property_tax
        taxable = tax_unit.members("mi_homestead_taxable_value", period)
        assessed = tax_unit.members("assessed_property_value", period)
        simulation = tax_unit.simulation
        holder = simulation.get_holder("assessed_property_value")
        inputs = holder.get_input_periods(simulation.branch_name)
        missing = (taxable < 0) & (assessed == 0)
        if period in inputs and missing.any():
            missing &= assessment_omitted(simulation, period, len(assessed))
        for prior in sorted(inputs, reverse=True):
            if not missing.any():
                break
            if prior.start < period.start:
                earlier = tax_unit.members("assessed_property_value", prior)
                assessed = where(missing & (earlier > 0), earlier, assessed)
                missing &= assessed == 0
        # Uprating can scale the -1 marker for a missing share.
        property_value = tax_unit.sum(where(taxable < 0, assessed, taxable))
        property_value_eligible = property_value <= p.property_value_limit
        household_resources_eligible = (
            tax_unit("mi_household_resources", period) <= p.household_resources_limit
        )
        return property_value_eligible & household_resources_eligible


def assessment_omitted(simulation, period, count):
    # Core fills a blank beside another owner's entry with zero. A direct
    # input array, without individual records, supplies every owner's value.
    situation = (
        simulation.situation_input
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )
    omitted = []
    for person in situation.get("people", {}).values():
        entries = person.get("assessed_property_value")
        if not isinstance(entries, dict):
            entries = {default: entries}
        omitted.append(
            not any(
                value is not None and (year is None or to_period(year).contains(period))
                for year, value in entries.items()
            )
        )
    if all(omitted) or count % len(omitted):
        return np.zeros(count, dtype=bool)
    return np.tile(omitted, count // len(omitted))
